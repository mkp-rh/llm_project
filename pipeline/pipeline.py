"""Main pipeline executor for workflow orchestration."""

import os
import json
import time
import uuid
from typing import Dict, List, Any, Optional
import sys

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from workflow_parser import WorkflowParser
from knowledge_graph import KnowledgeGraph
from libllm import LibLLM
from tool_executor import ToolManager, WorkflowTransition, HITLTransition
from libhitl import CLIProvider, QueueHITLProvider, ScriptHITLProvider, TelegramProvider, SignalProvider


class PipelineError(Exception):
    """Pipeline execution error."""

    pass


class Pipeline:
    """Main workflow pipeline executor - continuous daemon.

    Executes DOT workflow files with LLM agents, tools, and checkpointing.
    Runs continuously, restarting workflow when queue empties.
    """

    def __init__(self, config_path: str):
        """Initialize pipeline from config file.

        Args:
            config_path: Path to JSON configuration file
        """
        self.config_path = config_path
        self.config = self._load_config(config_path)

        # Validate required config fields
        self._validate_config()

        # Load workflow
        pipeline_path = os.path.join(
            os.path.dirname(config_path), self.config["pipeline"]
        )
        self.workflow_parser = WorkflowParser(pipeline_path)

        # Load system prompts
        system_prompt_path = os.path.join(
            os.path.dirname(config_path), self.config["system_prompt_file"]
        )
        with open(system_prompt_path, "r") as f:
            self.config_system_prompt = f.read()

        # Get graph-level system prompt and concatenate
        graph_system_prompt = self.workflow_parser.get_system_prompt()
        self.full_system_prompt = self.config_system_prompt
        if graph_system_prompt:
            self.full_system_prompt += "\n\n" + graph_system_prompt

        # Initialize state
        self.work_queue = []
        self.execution_count = 0

        # Initialize HITL provider
        self.hitl_provider = self._initialize_hitl_provider()

        # Load checkpoint if exists
        context_file_path = os.path.join(
            os.path.dirname(config_path), self.config["context_file"]
        )
        self.context_file = context_file_path

        if os.path.exists(self.context_file):
            self._load_checkpoint()

    def _load_config(self, config_path: str) -> Dict[str, Any]:
        """Load configuration from JSON file."""
        if not os.path.exists(config_path):
            raise PipelineError(f"Config file not found: {config_path}")

        with open(config_path, "r") as f:
            config = json.load(f)

        return config

    def _validate_config(self):
        """Validate required config fields."""
        required = [
            "cwd",
            "pipeline",
            "system_prompt_file",
            "context_file",
            "executors",
        ]
        missing = [field for field in required if field not in self.config]

        if missing:
            raise PipelineError(f"Missing required config fields: {missing}")

        if not self.config["executors"]:
            raise PipelineError("At least one executor required")

    def _initialize_hitl_provider(self):
        """Initialize HITL provider from config.

        Returns:
            LibHITL provider instance
        """
        hitl_config = self.config.get("hitl", {})

        # Get provider type
        provider_type = hitl_config.get("provider", "cli")
        provider_config = hitl_config.get("config", {})

        # Create provider
        if provider_type == "cli":
            return CLIProvider(provider_config)
        elif provider_type == "queue":
            return QueueHITLProvider(provider_config)
        elif provider_type == "script":
            return ScriptHITLProvider(provider_config)
        elif provider_type == "telegram":
            return TelegramProvider(provider_config)
        elif provider_type == "signal":
            return SignalProvider(provider_config)
        else:
            raise PipelineError(f"Unknown HITL provider: {provider_type}")

    def _load_checkpoint(self):
        """Load checkpoint and resume execution state."""
        with open(self.context_file, "r") as f:
            checkpoint = json.load(f)

        # Deserialize work queue (handles both regular and HITL items)
        self.work_queue = []
        for item in checkpoint.get("work_queue", []):
            if len(item) == 2:
                # Regular item: [node_id, kg_list]
                node_id, kg_list = item
                kg = KnowledgeGraph.from_list(kg_list)
                self.work_queue.append([node_id, kg])
            elif len(item) == 3:
                # HITL item: [node_id, kg_list, metadata]
                node_id, kg_list, metadata = item
                kg = KnowledgeGraph.from_list(kg_list)
                self.work_queue.append([node_id, kg, metadata])

        self.execution_count = checkpoint.get("execution_count", 0)

    def _save_checkpoint(self):
        """Save current state to checkpoint file."""
        work_queue_serialized = []
        for item in self.work_queue:
            if len(item) == 2:
                # Regular item: [node_id, kg]
                node_id, kg = item
                work_queue_serialized.append([node_id, kg.to_list()])
            elif len(item) == 3:
                # HITL item: [node_id, kg, metadata]
                node_id, kg, metadata = item
                work_queue_serialized.append([node_id, kg.to_list(), metadata])

        checkpoint = {
            "work_queue": work_queue_serialized,
            "execution_count": self.execution_count,
        }

        with open(self.context_file, "w") as f:
            json.dump(checkpoint, f, indent=2)

    def _select_executor(self, node_keyword: str) -> Dict[str, Any]:
        """Find first executor matching keyword.

        Args:
            node_keyword: Keyword from node attribute

        Returns:
            Executor config dict

        Raises:
            PipelineError: If no executor matches keyword
        """
        for executor in self.config["executors"]:
            if node_keyword in executor["keywords"]:
                return executor

        raise PipelineError(f"No executor found for keyword: {node_keyword}")

    def _build_node_context(
        self, node_id: str, node_info: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Build node context for tool manager.

        Args:
            node_id: Node identifier
            node_info: Node information from WorkflowParser

        Returns:
            Node context dict with edges and valid labels
        """
        return {
            "node_id": node_id,
            "attributes": node_info,
            "edges": {edge["label"]: edge["to_node"] for edge in node_info["edges"]},
            "valid_labels": [edge["label"] for edge in node_info["edges"]],
        }

    def _execute_node(self, node_id: str, knowledge_graph: KnowledgeGraph):
        """Execute a single workflow node.

        Args:
            node_id: Node identifier
            knowledge_graph: Current knowledge graph instance
        """
        # Get node info
        node_info = self.workflow_parser.get_node_info(node_id)

        # Handle special nodes
        if node_info["shape"] == "Msquare":
            # End node - just return (will restart workflow)
            return

        if node_info["shape"] == "Mdiamond":
            # Start node - transition immediately
            if node_info["edges"]:
                next_node = node_info["edges"][0]["to_node"]
                self.work_queue.append([next_node, knowledge_graph])
            return

        # Handle workflow HITL nodes (hexagon)
        if node_info["shape"] == "hexagon":
            self._execute_workflow_hitl_node(node_id, knowledge_graph)
            return

        # Regular node - execute with LLM
        # Get keyword (required for all non-special nodes)
        keyword = node_info.get("keyword")
        if not keyword:
            raise PipelineError(f"Node {node_id} missing required 'keyword' attribute")

        # Select LLM executor
        executor_config = self._select_executor(keyword)

        # Create LLM instance
        from libllm import LLMConfig

        provider_options = executor_config["config"].copy()
        provider_options["cwd"] = self.config["cwd"]
        llm_config = LLMConfig(
            provider=executor_config["service"],
            model=executor_config.get("model", executor_config["config"]["model"]),
            timeout=executor_config["config"].get("timeout", 600),
            context_length=executor_config["config"].get("context_length"),
            provider_options=provider_options,
        )
        llm = LibLLM.create(llm_config)

        # Build node context
        node_context = self._build_node_context(node_id, node_info)

        # Initialize tool manager with node_id
        tool_manager = ToolManager(
            self.config["cwd"],
            node_context,
            knowledge_graph,
            self.work_queue,
            node_id=node_id,
        )

        # Get tool definitions
        tools = tool_manager.get_tool_definitions()

        # Node execution loop (no iteration limit)
        chat_history = []
        node_prompt = self.workflow_parser.expand_variables(node_info["prompt"])

        # Append knowledge graph context to prompt
        if knowledge_graph._entries:
            kg_data = {}
            for node_id, data in knowledge_graph._entries:
                # Merge all KG entries (later entries override earlier)
                kg_data.update(data)

            if kg_data:
                node_prompt += f"\n\n{'='*60}\nCONTEXT FROM PREVIOUS NODES\n{'='*60}\n"
                node_prompt += json.dumps(kg_data, indent=2, default=str)
                node_prompt += f"\n{'='*60}\n"

        while True:
            # Build messages
            messages = [
                {"role": "system", "content": self.full_system_prompt},
                {"role": "user", "content": node_prompt},
            ]
            messages.extend(chat_history)

            # Call LLM
            try:
                response = llm.chat(messages, tools=tools)
            except Exception as e:
                # Handle timeout - retry
                if "timeout" in str(e).lower():
                    continue
                else:
                    raise PipelineError(f"LLM error: {e}")

            # Handle compression if provider returned compressed history
            if response.get("compressed_history"):
                chat_history = response["compressed_history"]
                print(f"[PIPELINE] Using compressed history from provider")

            # Add response to chat history
            chat_history.append(
                {
                    "role": "assistant",
                    "content": response.get("content", "") or "Calling tool",
                    "tool_calls": response.get("tool_calls", []),
                }
            )

            # Execute tools if present
            if response.get("tool_calls"):
                try:
                    # Set chat history snapshot for ask_human tool
                    tool_manager.ask_human_tool.set_chat_history_snapshot(chat_history)

                    results = tool_manager.execute_tools(response["tool_calls"])

                    # Add tool results to chat history
                    for tool_call, result in zip(response["tool_calls"], results):
                        chat_history.append(
                            {
                                "role": "tool",
                                "tool_call_id": tool_call.get("tool_call_id", ""),
                                "name": tool_call["name"],
                                "content": result["output"],
                            }
                        )

                except WorkflowTransition:
                    # Node complete - transition scheduled
                    break

                except HITLTransition as e:
                    # LLM requested human input - create HITL work item
                    self._handle_hitl_transition(node_id, knowledge_graph, e)
                    return
            else:
                # No tool calls - prompt LLM to continue
                chat_history.append(
                    {
                        "role": "user",
                        "content": "Continue your task, you must perform the actions by calling tools or ask the human for imput. If the task is complete then call the transition tool.",
                    }
                )

        # Node execution complete - chat history and KG will be GC'd

    def _execute_workflow_hitl_node(
        self, node_id: str, knowledge_graph: KnowledgeGraph
    ):
        """Execute a workflow-defined HITL node (hexagon shape).

        Args:
            node_id: Node identifier
            knowledge_graph: Current knowledge graph
        """
        node_info = self.workflow_parser.get_node_info(node_id)

        # Build question from node
        question_text = node_info.get("prompt", node_info.get("label", "Make a choice"))

        # Extract metadata from most recent KG entry (from previous node)
        # The transition tool stored metadata when transitioning to this HITL node
        metadata = {}
        if knowledge_graph._entries:
            # Get the last entry in the knowledge graph
            last_node, last_data = knowledge_graph._entries[-1]
            # Extract any metadata that was stored (skip internal keys starting with _)
            metadata = {k: v for k, v in last_data.items() if not k.startswith("_")}

        # If metadata exists, append it to the question as pretty JSON
        if metadata:
            import json

            metadata_json = json.dumps(metadata, indent=2, default=str)
            question_text = f"{question_text}\n\nMetadata:\n{metadata_json}"

        # Extract valid responses from outgoing edges
        valid_responses = []
        edge_map = {}
        for edge in node_info["edges"]:
            label = edge["label"]
            normalized = label.lower().strip()
            valid_responses.append(label)
            edge_map[normalized] = {"label": label, "to_node": edge["to_node"]}

        # Generate unique request ID
        request_id = f"workflow_{node_id}_{int(time.time()*1000)}"

        # Submit question to HITL provider
        self.hitl_provider.ask_workflow(
            request_id=request_id,
            question=question_text,
            valid_responses=valid_responses,
            node_context=node_info,
            knowledge_graph=knowledge_graph,
        )

        # Create HITL work item and add to queue
        hitl_metadata = {
            "request_id": request_id,
            "original_node_id": node_id,
            "question": question_text,
            "mode": "workflow",
            "valid_responses": valid_responses,
            "edge_map": edge_map,
            "tool_call_id": "",  # No tool call for workflow HITL
            "submitted_at": time.time(),
        }

        # Add HITL item to END of queue
        self.work_queue.append(["HITL_WORKFLOW", knowledge_graph, hitl_metadata])

    def _handle_hitl_transition(
        self, node_id: str, knowledge_graph: KnowledgeGraph, transition: HITLTransition
    ):
        """Handle HITLTransition exception by creating HITL work item.

        Args:
            node_id: Node that requested HITL
            knowledge_graph: Current knowledge graph
            transition: HITLTransition exception
        """
        # Submit question to HITL provider
        self.hitl_provider.ask_llm(
            request_id=transition.request_id, question=transition.question
        )

        # Create HITL metadata
        hitl_metadata = {
            "request_id": transition.request_id,
            "original_node_id": node_id,
            "question": transition.question,
            "mode": "llm",
            "chat_history": transition.chat_history,
            "node_context": transition.node_context,
            "tool_call_id": transition.node_context.get("tool_call_id", ""),
            "submitted_at": time.time(),
        }

        # Add HITL_LLM item to queue
        self.work_queue.append(["HITL_LLM", knowledge_graph, hitl_metadata])

    def _complete_workflow_hitl(
        self, knowledge_graph: KnowledgeGraph, hitl_metadata: Dict[str, Any], answer
    ):
        """Complete a workflow HITL after receiving answer.

        Args:
            knowledge_graph: Current knowledge graph
            hitl_metadata: HITL metadata dict
            answer: Answer from HITL provider
        """
        # Validate answer against valid responses
        normalized_answer = answer.value.lower().strip()
        valid_normalized = [r.lower().strip() for r in hitl_metadata["valid_responses"]]

        if normalized_answer not in valid_normalized:
            # Invalid response - reject and re-ask
            self.hitl_provider.reject_answer(
                hitl_metadata["request_id"],
                f"Invalid response '{answer.value}'. Valid responses: {', '.join(hitl_metadata['valid_responses'])}",
            )
            # Push back to END of queue to ask again
            self.work_queue.append(["HITL_WORKFLOW", knowledge_graph, hitl_metadata])
            return

        # Valid response - find matching edge
        edge_info = hitl_metadata["edge_map"][normalized_answer]
        next_node_id = edge_info["to_node"]

        # Update knowledge graph with response
        kg_updated = knowledge_graph.append(
            hitl_metadata["original_node_id"],
            {
                "hitl_question": hitl_metadata["question"],
                "hitl_answer": answer.value,
                "hitl_timestamp": answer.timestamp,
                "hitl_mode": "workflow",
                "hitl_selected_edge": edge_info["label"],
            },
        )

        # Add next node to queue (regular node)
        self.work_queue.append([next_node_id, kg_updated])

    def _complete_llm_hitl(
        self, knowledge_graph: KnowledgeGraph, hitl_metadata: Dict[str, Any], answer
    ):
        """Complete an LLM HITL after receiving answer.

        This RESUMES the original node execution with the human's answer
        added to the chat history.

        Args:
            knowledge_graph: Current knowledge graph
            hitl_metadata: HITL metadata dict
            answer: Answer from HITL provider
        """
        # Restore node context
        node_id = hitl_metadata["original_node_id"]
        node_info = self.workflow_parser.get_node_info(node_id)

        # Restore chat history
        chat_history = hitl_metadata["chat_history"].copy()

        # Add tool result showing human's response
        chat_history.append(
            {
                "role": "tool",
                "tool_call_id": hitl_metadata.get("tool_call_id", ""),
                "name": "ask_human",
                "content": f"[Human Response]: {answer.value}",
            }
        )

        # Resume node execution with updated history
        self._resume_node_execution(
            node_id, knowledge_graph, chat_history, hitl_metadata["node_context"]
        )

    def _resume_node_execution(
        self,
        node_id: str,
        knowledge_graph: KnowledgeGraph,
        chat_history: List[Dict[str, Any]],
        node_context: Dict[str, Any],
    ):
        """Resume a node's execution after HITL answer received.

        This continues the LLM conversation with the answer included.

        Args:
            node_id: Node to resume
            knowledge_graph: Current knowledge graph
            chat_history: Restored chat history with answer
            node_context: Node context
        """
        node_info = self.workflow_parser.get_node_info(node_id)

        # Re-initialize LLM and tool manager
        executor_config = self._select_executor(node_info.get("keyword"))
        from libllm import LLMConfig

        provider_options = executor_config["config"].copy()
        provider_options["cwd"] = self.config["cwd"]
        llm_config = LLMConfig(
            provider=executor_config["service"],
            model=executor_config.get("model", executor_config["config"]["model"]),
            timeout=executor_config["config"].get("timeout", 600),
            context_length=executor_config["config"].get("context_length"),
            provider_options=provider_options,
        )
        llm = LibLLM.create(llm_config)

        tool_manager = ToolManager(
            self.config["cwd"],
            node_context,
            knowledge_graph,
            self.work_queue,
            node_id=node_id,
        )

        tools = tool_manager.get_tool_definitions()
        node_prompt = self.workflow_parser.expand_variables(node_info["prompt"])

        # Continue LLM execution loop (same as normal node execution)
        while True:
            # Build messages with restored history
            messages = [
                {"role": "system", "content": self.full_system_prompt},
                {"role": "user", "content": node_prompt},
            ]
            messages.extend(chat_history)

            # Call LLM - it will process the human's answer and continue
            try:
                response = llm.chat(messages, tools=tools)
            except Exception as e:
                if "timeout" in str(e).lower():
                    continue
                else:
                    raise PipelineError(f"LLM error: {e}")

            # Handle compression if provider returned compressed history
            if response.get("compressed_history"):
                chat_history = response["compressed_history"]
                print(f"[PIPELINE] Using compressed history from provider")

            # Add response to chat history
            chat_history.append(
                {
                    "role": "assistant",
                    "content": response.get("content", ""),
                    "tool_calls": response.get("tool_calls", []),
                }
            )

            # Execute tools
            if response.get("tool_calls"):
                try:
                    # Set chat history snapshot for ask_human tool
                    tool_manager.ask_human_tool.set_chat_history_snapshot(chat_history)

                    results = tool_manager.execute_tools(response["tool_calls"])

                    # Add tool results to chat history
                    for tool_call, result in zip(response["tool_calls"], results):
                        chat_history.append(
                            {
                                "role": "tool",
                                "tool_call_id": tool_call.get("tool_call_id", ""),
                                "name": tool_call["name"],
                                "content": result["output"],
                            }
                        )

                except WorkflowTransition:
                    # Node completed - transition to next node
                    break

                except HITLTransition as e:
                    # Another HITL request - handle it
                    self._handle_hitl_transition(node_id, knowledge_graph, e)
                    return
            else:
                # No tool calls - prompt LLM to continue
                chat_history.append({"role": "user", "content": "Continue your task."})

    def run(self, one_shot: bool = False) -> Optional[Dict[str, Any]]:
        """Execute workflow continuously.

        Runs forever processing the workflow. When work queue empties,
        restarts workflow from beginning. Saves checkpoints after each node.

        Args:
            one_shot: If True, exit after one workflow cycle (for testing)

        Returns:
            If one_shot=True, returns execution summary dict.
            If one_shot=False, never returns (runs forever).
        """
        cycles = 0
        nodes_executed = []

        # Main loop - runs forever (unless one_shot)
        while True:
            # Step 1: If queue empty, restart workflow
            if not self.work_queue:
                start_node = self.workflow_parser.get_start_node()
                empty_kg = KnowledgeGraph()
                self.work_queue.append([start_node, empty_kg])
                cycles += 1

                # Exit after one cycle if testing
                if one_shot and cycles > 1:
                    return {
                        "cycles": cycles,
                        "nodes_executed": nodes_executed,
                        "completed": True,
                    }

                # Save checkpoint after restart
                self._save_checkpoint()

            # Step 2: Pop work item
            work_item = self.work_queue.pop(0)

            # Step 3: Check if this is a HITL item
            if len(work_item) == 3:
                # HITL item: [node_id, kg, metadata]
                node_id, kg, hitl_metadata = work_item

                if node_id.startswith("HITL_"):
                    # Check if answer is available (non-blocking)
                    try:
                        answer = self.hitl_provider.check_answer(
                            hitl_metadata["request_id"]
                        )
                    except KeyError:
                        # Question not asked yet in this session (checkpoint restored)
                        # Re-ask the question
                        if node_id == "HITL_WORKFLOW":
                            self.hitl_provider.ask_workflow(
                                hitl_metadata["request_id"],
                                hitl_metadata["question"],
                                hitl_metadata["valid_responses"],
                            )
                        else:  # HITL_LLM
                            self.hitl_provider.ask_llm(
                                hitl_metadata["request_id"], hitl_metadata["question"]
                            )
                        answer = None  # Continue with normal flow

                    if answer is None:
                        # Answer not ready yet
                        # Check if queue is empty OR only has HITL items - need to block for input
                        if not self.work_queue or self._queue_only_has_hitl_items():
                            # All items are waiting - must block for input
                            try:
                                answer = self.hitl_provider.get_answer(
                                    hitl_metadata["request_id"]
                                )
                            except KeyboardInterrupt:
                                # User wants to exit - re-add this item and save
                                self.work_queue.insert(0, work_item)
                                self._save_checkpoint()
                                print("\nCheckpoint saved. Exiting...")
                                raise
                        else:
                            # Other work available - push to END and continue
                            self.work_queue.append(work_item)
                            continue

                    # Answer ready - complete the HITL
                    if answer:
                        if node_id == "HITL_WORKFLOW":
                            self._complete_workflow_hitl(kg, hitl_metadata, answer)
                        else:  # HITL_LLM
                            self._complete_llm_hitl(kg, hitl_metadata, answer)
                        nodes_executed.append(
                            f"{node_id}({hitl_metadata['request_id']})"
                        )

                        # Save checkpoint after HITL completion
                        self._save_checkpoint()

                    # HITL item processed - continue to next iteration
                    continue

            # Step 4: Regular node or non-HITL item
            if len(work_item) == 2:
                node_id, kg = work_item
            else:
                # Shouldn't happen, but handle gracefully
                node_id, kg = work_item[0], work_item[1]

            # Execute node (may raise KeyboardInterrupt during LLM execution)
            try:
                self._execute_node(node_id, kg)
                nodes_executed.append(node_id)
            except KeyboardInterrupt:
                # During regular node execution - re-add to queue and save
                self.work_queue.insert(0, [node_id, kg])
                self._save_checkpoint()
                print("\nCheckpoint saved. Exiting...")
                raise

            # Step 5: Save checkpoint after node completes
            self._save_checkpoint()

            # Step 6: Go to start (continue loop)

    def _queue_only_has_hitl_items(self) -> bool:
        """Check if work queue only contains HITL items waiting for answers.

        Returns:
            True if all items in queue are HITL items, False otherwise
        """
        if not self.work_queue:
            return False

        for item in self.work_queue:
            # Check if this is a HITL item
            if len(item) == 3 and item[0].startswith("HITL_"):
                continue
            else:
                # Found a non-HITL item
                return False

        # All items are HITL
        return True
