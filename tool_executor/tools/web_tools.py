"""Web tools - search and fetch."""

import os
import hashlib
from typing import Dict, Any
from ..base import BaseTool


class WebSearch(BaseTool):
    """Search web using DuckDuckGo.
    
    Parameters:
    - query (string, required): Search query
    
    Returns: Top 10 results with title, snippet, URL
    """
    
    name = "web_search"
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            query = params.get("query")
            
            if not query:
                return {"success": False, "output": "Missing required parameter: query"}
            
            # Import duckduckgo-search
            try:
                from duckduckgo_search import DDGS
            except ImportError:
                return {
                    "success": False,
                    "output": "duckduckgo-search package not installed. Run: pip install duckduckgo-search"
                }
            
            # Perform search
            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=10))
            
            if not results:
                return {"success": True, "output": "(no results)"}
            
            # Format output
            output_lines = []
            for i, result in enumerate(results, 1):
                title = result.get('title', 'No title')
                snippet = result.get('body', '')
                url = result.get('href', '')
                output_lines.append(f"{i}. {title}\n   {snippet}\n   {url}")
            
            output = '\n\n'.join(output_lines)
            return {"success": True, "output": output}
            
        except Exception as e:
            return {"success": False, "output": f"Error searching web: {str(e)}"}


class WebGet(BaseTool):
    """Fetch webpage and save to file.
    
    Parameters:
    - url (string, required): URL to fetch
    - output_path (string, optional): Save location (default: auto-generated)
    
    Returns: File path where content was saved
    
    Behavior:
    - JSON/XML/RSS: Save structured data as-is
    - Binary (images, PDFs): Save binary content
    - HTML: Extract text with trafilatura, save as .txt
    - If extraction fails: Save original HTML
    """
    
    name = "web_get"
    
    def __call__(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            url = params.get("url")
            output_path = params.get("output_path")
            
            if not url:
                return {"success": False, "output": "Missing required parameter: url"}
            
            # Import requests
            try:
                import requests
            except ImportError:
                return {"success": False, "output": "requests package not installed"}
            
            # Fetch URL
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            
            content_type = response.headers.get('content-type', '').lower()
            
            # Determine output path
            if not output_path:
                # Generate filename from URL
                url_hash = hashlib.md5(url.encode()).hexdigest()[:8]
                downloads_dir = os.path.join(self.cwd, 'downloads')
                os.makedirs(downloads_dir, exist_ok=True)
                
                # Determine extension based on content type
                if 'json' in content_type:
                    ext = 'json'
                elif 'xml' in content_type or 'rss' in content_type:
                    ext = 'xml'
                elif 'image' in content_type:
                    ext = content_type.split('/')[-1].split(';')[0]
                elif 'pdf' in content_type:
                    ext = 'pdf'
                else:
                    ext = 'txt'
                
                output_path = os.path.join('downloads', f'web_{url_hash}.{ext}')
            
            # Validate path
            error = self.validate_path(output_path)
            if error:
                return {"success": False, "output": error}
            
            full_path = os.path.join(self.cwd, output_path)
            os.makedirs(os.path.dirname(full_path), exist_ok=True)
            
            # Process based on content type
            if 'json' in content_type or 'xml' in content_type or 'rss' in content_type:
                # Save structured data as-is
                with open(full_path, 'w') as f:
                    f.write(response.text)
                return {"success": True, "output": f"Saved structured data to: {output_path}"}
                
            elif 'image' in content_type or 'pdf' in content_type or 'application/' in content_type:
                # Save binary content
                with open(full_path, 'wb') as f:
                    f.write(response.content)
                return {"success": True, "output": f"Saved binary content to: {output_path}"}
                
            else:
                # HTML - try to extract text
                try:
                    import trafilatura
                    text = trafilatura.extract(response.text, include_comments=False)
                    
                    if text:
                        # Successfully extracted
                        # Truncate if too long
                        MAX_LENGTH = 50000
                        if len(text) > MAX_LENGTH:
                            text = text[:MAX_LENGTH] + "\n\n[Content truncated...]"
                        
                        with open(full_path, 'w') as f:
                            f.write(text)
                        return {"success": True, "output": f"Saved extracted text to: {output_path}"}
                    else:
                        # Extraction failed - save original HTML
                        with open(full_path, 'w') as f:
                            f.write(response.text)
                        return {"success": True, "output": f"Saved original HTML to: {output_path}"}
                        
                except ImportError:
                    # trafilatura not available - save HTML
                    with open(full_path, 'w') as f:
                        f.write(response.text)
                    return {"success": True, "output": f"Saved HTML to: {output_path} (trafilatura not installed)"}
            
        except requests.Timeout:
            return {"success": False, "output": "Request timed out"}
        except requests.RequestException as e:
            return {"success": False, "output": f"Error fetching URL: {str(e)}"}
        except Exception as e:
            return {"success": False, "output": f"Error in web_get: {str(e)}"}
