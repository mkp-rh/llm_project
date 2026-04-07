"""Quick reference guide for WorkflowParser."""

from project.workflow_parser import WorkflowParser, WorkflowParseError

# =============================================================================
# BASIC USAGE
# =============================================================================

# 1. Load a workflow
parser = WorkflowParser("workflow.dot")

# 2. Validate it
errors = parser.validate()
if errors:
    for error in errors:
        print(f"Error: {error}")
    exit(1)

# 3. Get start node
current_node = parser.get_start_node()

# 4. Get node information
node_info = parser.get_node_info(current_node)
print(f"Node: {node_info['id']}")
print(f"Keyword: {node_info['keyword']}")
print(f"Prompt: {node_info['prompt']}")
print(f"Edges: {len(node_info['edges'])}")

# 5. Navigate edges
for edge in node_info['edges']:
    print(f"  -> {edge['to_node']} (via {edge['label']})")

# =============================================================================
# GRAPH-LEVEL ATTRIBUTES
# =============================================================================

# Get system prompt for LLM
system_prompt = parser.get_system_prompt()

# Get goal for variable expansion
goal = parser.get_graph_goal()

# Expand variables in text
text_with_vars = "The goal is: $goal"
expanded = parser.expand_variables(text_with_vars)

# =============================================================================
# WORKFLOW TRAVERSAL PATTERN
# =============================================================================

def execute_workflow(workflow_file, llm):
    """Example workflow execution pattern."""
    parser = WorkflowParser(workflow_file)
    
    # Validate first
    errors = parser.validate()
    if errors:
        raise ValueError(f"Invalid workflow: {errors}")
    
    # Start execution
    current = parser.get_start_node()
    system_prompt = parser.get_system_prompt()
    
    while True:
        info = parser.get_node_info(current)
        
        # End condition
        if info['shape'] == 'Msquare':
            print("Workflow complete!")
            break
        
        # Skip start node
        if info['shape'] == 'Mdiamond':
            current = info['edges'][0]['to_node']
            continue
        
        # Execute task
        keyword = info['keyword']
        prompt = parser.expand_variables(info['prompt'])
        error_prompt = info['error_prompt']
        
        # Call LLM (pseudocode)
        response = llm.chat(
            system=system_prompt,
            prompt=prompt,
            keyword=keyword
        )
        
        # Route to next node based on response
        # (This would need actual routing logic)
        next_label = determine_next_transition(response, info['edges'])
        
        # Find edge with matching label
        next_node = None
        for edge in info['edges']:
            if edge['label'] == next_label:
                next_node = edge['to_node']
                break
        
        if not next_node:
            raise ValueError(f"No matching edge for label: {next_label}")
        
        current = next_node

# =============================================================================
# ERROR HANDLING
# =============================================================================

try:
    parser = WorkflowParser("workflow.dot")
    start = parser.get_start_node()
    info = parser.get_node_info(start)
    
except FileNotFoundError as e:
    print(f"File not found: {e}")
    
except WorkflowParseError as e:
    print(f"Parse error: {e}")
    
except KeyError as e:
    print(f"Node not found: {e}")

# =============================================================================
# INSPECTION UTILITIES
# =============================================================================

def print_workflow_summary(workflow_file):
    """Print a summary of the workflow."""
    parser = WorkflowParser(workflow_file)
    
    print(f"Workflow: {workflow_file}")
    print(f"Nodes: {len(parser.get_all_nodes())}")
    print(f"Goal: {parser.get_graph_goal()}")
    print()
    
    print("Node List:")
    for node_id in parser.get_all_nodes():
        info = parser.get_node_info(node_id)
        print(f"  {node_id:15} {info['shape']:10} keyword={info['keyword']}")
        for edge in info['edges']:
            print(f"    -> {edge['to_node']} ({edge['label']})")
    
    print()
    errors = parser.validate()
    if errors:
        print("Validation Errors:")
        for error in errors:
            print(f"  - {error}")
    else:
        print("✓ Valid workflow")

# =============================================================================
# CREATING DOT FILES
# =============================================================================

"""
Example workflow.dot file:

digraph MyWorkflow {
    // Graph attributes
    graph [
        goal = "Accomplish the task",
        system_prompt = "You are a helpful assistant."
    ]
    
    // Start node (required, exactly one)
    start [shape=Mdiamond, label="Start"]
    
    // Task nodes
    task1 [
        label = "First Task",
        keyword = "accurate",
        prompt = "Do the first task carefully. Goal: $goal",
        error_prompt = "Please provide valid output."
    ]
    
    task2 [
        label = "Second Task",
        keyword = "fast",
        prompt = "Do the second task quickly.",
        error_prompt = "Invalid format."
    ]
    
    // End node (recommended, one or more)
    done [shape=Msquare, label="Done"]
    
    // Edges with labels for routing
    start -> task1 [label="begin"]
    task1 -> task2 [label="continue"]
    task1 -> done [label="skip"]
    task2 -> done [label="complete"]
}
"""

# =============================================================================
# INTEGRATION WITH LIBLLM
# =============================================================================

def execute_node_with_llm(parser, node_id, llm_instance):
    """Execute a single node with LibLLM."""
    info = parser.get_node_info(node_id)
    
    # Skip special nodes
    if info['shape'] in ('Mdiamond', 'Msquare'):
        return None
    
    # Build messages
    system_prompt = parser.get_system_prompt()
    prompt = parser.expand_variables(info['prompt'])
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": prompt}
    ]
    
    # Call LLM
    response = llm_instance.chat(messages)
    
    return response

# =============================================================================
# INTEGRATION WITH KNOWLEDGE GRAPH
# =============================================================================

def execute_with_context(parser, node_id, llm, knowledge_graph):
    """Execute node with knowledge graph context."""
    info = parser.get_node_info(node_id)
    
    # Get relevant context from knowledge graph
    context = knowledge_graph.search(lambda entry: True)  # Get all
    
    # Build prompt with context
    prompt = parser.expand_variables(info['prompt'])
    context_str = "\n".join(f"- {title}: {data}" for title, data in context)
    full_prompt = f"{prompt}\n\nContext:\n{context_str}"
    
    # Execute
    response = llm.chat([{"role": "user", "content": full_prompt}])
    
    # Store result in knowledge graph
    new_graph = knowledge_graph.append(node_id, {
        "prompt": prompt,
        "response": response['content']
    })
    
    return response, new_graph
