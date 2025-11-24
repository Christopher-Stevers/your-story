"""
Script to export OpenAPI schema from the FastAPI application.
Run this script to generate openapi.json and openapi.yaml files.
"""
import json
import yaml
from server import app

def export_openapi_schema():
    """Export OpenAPI schema to JSON and YAML files"""
    openapi_schema = app.openapi()
    
    # Export as JSON
    with open("openapi.json", "w", encoding="utf-8") as f:
        json.dump(openapi_schema, f, indent=2, ensure_ascii=False)
    print("✓ OpenAPI schema exported to openapi.json")
    
    # Export as YAML
    with open("openapi.yaml", "w", encoding="utf-8") as f:
        yaml.dump(openapi_schema, f, default_flow_style=False, sort_keys=False, allow_unicode=True)
    print("✓ OpenAPI schema exported to openapi.yaml")
    
    print("\nSchema info:")
    print(f"  - Title: {openapi_schema.get('info', {}).get('title', 'N/A')}")
    print(f"  - Version: {openapi_schema.get('info', {}).get('version', 'N/A')}")
    print(f"  - Endpoints: {len(openapi_schema.get('paths', {}))}")

if __name__ == "__main__":
    export_openapi_schema()

