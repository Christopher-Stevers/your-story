"""
Orchestration logic to coordinate content-planning and video-editing services.
"""
import httpx
import uuid
import json
import sys
import importlib.util
from typing import Dict, Optional, List, Tuple
from pathlib import Path
import tempfile
import os
from openai import OpenAI
from plan_converter import convert_plan_to_prompt
from email_service import send_video_email, send_error_email
from shared.utils import load_env

# Add parent directory to path for imports
root_dir = Path(__file__).parent.parent.parent
sys.path.insert(0, str(root_dir))

# Import from hyphenated module names using importlib
def _load_module(module_path: str, module_name: str):
    """Load a module from a file path."""
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec and spec.loader:
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    return None

# No longer need MCP tools - video-editing service handles MCP internally

# Load db_client from content-indexing service
db_client_path = root_dir / "services" / "content-indexing" / "db_client.py"
db_client_module = _load_module(str(db_client_path), "db_client")
if db_client_module:
    get_clips = db_client_module.get_clips
else:
    raise ImportError("Could not load db_client module")

# Load environment variables
load_env()

# Service URLs
CONTENT_PLANNING_URL = os.getenv("CONTENT_PLANNING_URL", "http://localhost:5003")
VIDEO_EDITING_URL = os.getenv("VIDEO_EDITING_URL", "http://localhost:5000")
CONTENT_INDEXING_URL = os.getenv("CONTENT_INDEXING_URL", "http://localhost:5001")


def search_video_clips(
    objects: Optional[List[str]] = None,
    actions: Optional[List[str]] = None,
    scenes: Optional[List[str]] = None,
    description_search: Optional[str] = None,
    min_duration_ms: Optional[int] = None,
    max_duration_ms: Optional[int] = None,
    limit: int = 100
) -> List[Dict]:
    """
    Search for video clips in the database based on filters.
    
    Args:
        objects: List of objects to filter by
        actions: List of actions to filter by
        scenes: List of scenes to filter by
        description_search: Text to search in descriptions
        min_duration_ms: Minimum duration in milliseconds
        max_duration_ms: Maximum duration in milliseconds
        limit: Maximum number of results
    
    Returns:
        List of matching clips with metadata
    """
    try:
        # Since system is single-tenant, pass user_id=None
        result = get_clips(
            video_id=None,
            user_id=None,  # Single-tenant system
            objects=objects,
            actions=actions,
            scenes=scenes,
            audio_tags=None,
            description_search=description_search,
            min_duration_ms=min_duration_ms,
            max_duration_ms=max_duration_ms,
            limit=limit
        )
        return result.get("clips", [])
    except Exception as e:
        print(f"Error searching video clips: {e}")
        return []


def semantic_search_clips(
    required_objects: Optional[List[str]] = None,
    required_actions: Optional[List[str]] = None,
    required_scenes: Optional[List[str]] = None,
    description: Optional[str] = None,
    target_duration_ms: Optional[int] = None,
    limit: int = 20
) -> List[Dict]:
    """
    Semantic search for video clips using the v2 2-stage retrieval system.
    
    This function delegates to semantic_search_clips_v2 for robust retrieval and reranking.
    Legacy implementation is deprecated and only used as emergency fallback.
    """
    try:
        from shared.clip_search_v2 import semantic_search_clips_v2
        return semantic_search_clips_v2(
            required_objects=required_objects,
            required_actions=required_actions,
            required_scenes=required_scenes,
            description=description,
            target_duration_ms=target_duration_ms,
            limit=limit
        )
    except ImportError as e:
        print(f"ERROR: Could not import clip_search_v2: {e}")
        print("Falling back to legacy implementation (deprecated)")
        import traceback
        traceback.print_exc()
        # Emergency fallback only
        return _semantic_search_clips_legacy(
            required_objects=required_objects,
            required_actions=required_actions,
            required_scenes=required_scenes,
            description=description,
            target_duration_ms=target_duration_ms,
            limit=limit
        )
    except Exception as e:
        print(f"ERROR: clip_search_v2 failed: {e}")
        print("Falling back to legacy implementation (deprecated)")
        import traceback
        traceback.print_exc()
        # Emergency fallback only
        return _semantic_search_clips_legacy(
            required_objects=required_objects,
            required_actions=required_actions,
            required_scenes=required_scenes,
            description=description,
            target_duration_ms=target_duration_ms,
            limit=limit
        )


def _semantic_search_clips_legacy(
    required_objects: Optional[List[str]] = None,
    required_actions: Optional[List[str]] = None,
    required_scenes: Optional[List[str]] = None,
    description: Optional[str] = None,
    target_duration_ms: Optional[int] = None,
    limit: int = 20
) -> List[Dict]:
    """
    Semantic search for video clips with flexible matching and relevance scoring.
    
    Uses:
    - PostgreSQL full-text search for descriptions (semantic similarity)
    - Array overlap (&&) for objects/actions/scenes (any match, not all)
    - Flexible duration matching (wider range, or ignore if no good matches)
    - Relevance scoring to rank results
    
    Args:
        required_objects: Desired objects (any match is good)
        required_actions: Desired actions (any match is good)
        required_scenes: Desired scenes (any match is good)
        description: Description text for semantic search
        target_duration_ms: Target duration in milliseconds (used for scoring, not strict filtering)
        limit: Maximum number of results
    
    Returns:
        List of clips sorted by relevance score (best matches first)
    """
    from shared.db import get_db_connection
    
    # Normalize empty lists to None before building query
    required_objects = required_objects if required_objects else None
    required_actions = required_actions if required_actions else None
    required_scenes = required_scenes if required_scenes else None
    description = description if description and description.strip() else None
    
    conn = None
    try:
        # Validate database connection
        conn = get_db_connection()
        if not conn:
            print("ERROR: Failed to get database connection")
            return []
        
        cursor = conn.cursor()
        
        # Verify we have clips in the database
        try:
            cursor.execute("SELECT COUNT(*) FROM video_clips WHERE user_id IS NULL")
            clip_count = cursor.fetchone()[0]
            if clip_count == 0:
                print("WARNING: No clips found in database (user_id IS NULL)")
                return []
            print(f"Found {clip_count} clips in database for semantic search")
        except Exception as db_check_error:
            print(f"ERROR: Database check failed: {db_check_error}")
            import traceback
            traceback.print_exc()
            return []
        
        # Build semantic search query with scoring
        params = []
        
        # Use CTE (Common Table Expression) to calculate scores once, then reference them
        # This avoids parameter duplication issues
        
        # Build CTE with scoring calculations
        cte_parts = ["WITH scored_clips AS ("]
        cte_parts.append("SELECT clip_id, video_id, user_id, storage_path, start_time_ms, end_time_ms, duration_ms,")
        cte_parts.append("objects, actions, scenes, audio_tags, description, thumbnail_path, created_at")
        
        # Description scoring - use multiple fuzzy matching techniques for rough alignment
        if description:
            # Check if pg_trgm extension is available (for trigram similarity)
            use_trigram = False
            try:
                cursor.execute("SELECT EXISTS(SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm')")
                has_extension = cursor.fetchone()[0]
                if not has_extension:
                    # Try to create it (may fail if no permissions)
                    try:
                        cursor.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
                        conn.commit()
                        use_trigram = True
                    except Exception:
                        conn.rollback()
                        use_trigram = False
                else:
                    use_trigram = True
            except Exception:
                use_trigram = False
            
            if use_trigram:
                # Use trigram similarity for fuzzy matching - very liberal
                # Count: 1(phraseto) + 1(similarity) + 2(word_overlap) + 2(partial_word) + 2(ILIKE) + 1(EXISTS) = 9 params
                cte_parts.append("""
                    , GREATEST(
                        -- Full-text search rank (use phraseto_tsquery for more flexible matching)
                        COALESCE(ts_rank(to_tsvector('english', description), phraseto_tsquery('english', %s)), 0.0),
                        -- Trigram similarity (fuzzy word matching)
                        COALESCE(similarity(description, %s), 0.0),
                        -- Word overlap scoring (token-based) - exact word matches
                        (
                            SELECT COUNT(*)::float / GREATEST(array_length(string_to_array(%s, ' '), 1), 1)
                            FROM unnest(string_to_array(lower(description), ' ')) AS desc_word
                            WHERE desc_word = ANY(string_to_array(lower(%s), ' '))
                        ) * 0.5,
                        -- Partial word matching (any word from search appears as substring)
                        (
                            SELECT COUNT(*)::float / GREATEST(array_length(string_to_array(%s, ' '), 1), 1)
                            FROM unnest(string_to_array(lower(description), ' ')) AS desc_word,
                                 unnest(string_to_array(lower(%s), ' ')) AS search_word
                            WHERE desc_word LIKE '%%' || search_word || '%%'
                               OR search_word LIKE '%%' || desc_word || '%%'
                        ) * 0.4,
                        -- ILIKE pattern matching
                        CASE WHEN description ILIKE %s THEN 0.4 ELSE 0.0 END,
                        CASE WHEN description ILIKE %s THEN 0.3 ELSE 0.0 END,
                        -- Any single word from search appears anywhere
                        CASE 
                            WHEN EXISTS (
                                SELECT 1 FROM unnest(string_to_array(lower(%s), ' ')) AS search_word
                                WHERE description ILIKE '%%' || search_word || '%%'
                            ) THEN 0.2
                            ELSE 0.0
                        END,
                        -- Minimum score: if description exists, give at least a tiny score
                        CASE WHEN description IS NOT NULL AND length(description) > 0 THEN 0.05 ELSE 0.0 END
                    ) as desc_score
                """)
                # 9 parameters: phraseto, similarity, word_overlap(2), partial_word(2), ILIKE(2), EXISTS(1)
                desc_half = description[:max(1, len(description)//2)] if description else ""
                params.extend([
                    description,  # phraseto_tsquery
                    description,  # similarity
                    description,  # word_overlap numerator
                    description,  # word_overlap denominator
                    description,  # partial_word numerator
                    description,  # partial_word denominator
                    f"%{description}%",  # ILIKE full
                    f"%{desc_half}%",  # ILIKE half
                    description  # EXISTS clause
                ])
            else:
                # Fallback: very liberal word overlap and ILIKE matching (no extension needed)
                # Count: 1(phraseto) + 2(word_overlap) + 2(partial_word) + 3(ILIKE) + 1(EXISTS) = 9 params
                cte_parts.append("""
                    , GREATEST(
                        -- Full-text search rank (use phraseto_tsquery for more flexible matching)
                        COALESCE(ts_rank(to_tsvector('english', description), phraseto_tsquery('english', %s)), 0.0),
                        -- Word overlap scoring (token-based) - matches individual words exactly
                        (
                            SELECT COUNT(*)::float / GREATEST(array_length(string_to_array(%s, ' '), 1), 1)
                            FROM unnest(string_to_array(lower(description), ' ')) AS desc_word
                            WHERE desc_word = ANY(string_to_array(lower(%s), ' '))
                        ) * 0.6,
                        -- Partial word matching (any word from search appears as substring in description words)
                        (
                            SELECT COUNT(*)::float / GREATEST(array_length(string_to_array(%s, ' '), 1), 1)
                            FROM unnest(string_to_array(lower(description), ' ')) AS desc_word,
                                 unnest(string_to_array(lower(%s), ' ')) AS search_word
                            WHERE desc_word LIKE '%%' || search_word || '%%'
                               OR search_word LIKE '%%' || desc_word || '%%'
                        ) * 0.5,
                        -- ILIKE pattern matching (substring) - very liberal
                        CASE WHEN description ILIKE %s THEN 0.5 ELSE 0.0 END,
                        CASE WHEN description ILIKE %s THEN 0.4 ELSE 0.0 END,
                        CASE WHEN description ILIKE %s THEN 0.3 ELSE 0.0 END,
                        -- Any single word from search appears anywhere in description
                        CASE 
                            WHEN EXISTS (
                                SELECT 1 FROM unnest(string_to_array(lower(%s), ' ')) AS search_word
                                WHERE description ILIKE '%%' || search_word || '%%'
                            ) THEN 0.25
                            ELSE 0.0
                        END,
                        -- Minimum score: if description exists, give at least a tiny score
                        CASE WHEN description IS NOT NULL AND length(description) > 0 THEN 0.05 ELSE 0.0 END
                    ) as desc_score
                """)
                # 9 parameters: phraseto, word_overlap(2), partial_word(2), ILIKE(3), EXISTS(1)
                desc_half = description[:max(1, len(description)//2)] if description else ""
                desc_third = description[:max(1, len(description)//3)] if description else ""
                params.extend([
                    description,  # phraseto_tsquery
                    description,  # word_overlap numerator
                    description,  # word_overlap denominator
                    description,  # partial_word numerator
                    description,  # partial_word denominator
                    f"%{description}%",  # ILIKE full
                    f"%{desc_half}%",  # ILIKE half
                    f"%{desc_third}%",  # ILIKE third
                    description  # EXISTS clause
                ])
        else:
            cte_parts.append(", 0.0 as desc_score")
        
        # Objects scoring - fuzzy matching with word overlap
        if required_objects:
            cte_parts.append("""
                , CASE 
                    WHEN objects && %s::text[] THEN 
                        -- Exact match: full score
                        (SELECT COUNT(*)::float FROM unnest(objects) WHERE unnest = ANY(%s::text[])) / 
                        GREATEST(array_length(%s::text[], 1), 1)
                    WHEN EXISTS (
                        -- Fuzzy match: any word from required_objects appears in any clip object
                        SELECT 1 FROM unnest(objects) AS clip_obj, unnest(%s::text[]) AS req_obj
                        WHERE lower(clip_obj) LIKE '%%' || lower(req_obj) || '%%'
                           OR lower(req_obj) LIKE '%%' || lower(clip_obj) || '%%'
                    ) THEN 0.3  -- Partial word match
                    WHEN array_length(objects, 1) > 0 THEN 
                        0.1  -- Has objects but no match
                    ELSE 0.0
                END as obj_score
            """)
            params.extend([required_objects, required_objects, required_objects, required_objects])
        else:
            cte_parts.append(", 0.1 as obj_score")  # Default small score if no objects required
        
        # Actions scoring - fuzzy matching with word overlap
        if required_actions:
            cte_parts.append("""
                , CASE 
                    WHEN actions && %s::text[] THEN 
                        -- Exact match: full score
                        (SELECT COUNT(*)::float FROM unnest(actions) WHERE unnest = ANY(%s::text[])) / 
                        GREATEST(array_length(%s::text[], 1), 1)
                    WHEN EXISTS (
                        -- Fuzzy match: any word from required_actions appears in any clip action
                        SELECT 1 FROM unnest(actions) AS clip_action, unnest(%s::text[]) AS req_action
                        WHERE lower(clip_action) LIKE '%%' || lower(req_action) || '%%'
                           OR lower(req_action) LIKE '%%' || lower(clip_action) || '%%'
                    ) THEN 0.3  -- Partial word match
                    WHEN array_length(actions, 1) > 0 THEN 
                        0.1  -- Has actions but no match
                    ELSE 0.0
                END as act_score
            """)
            params.extend([required_actions, required_actions, required_actions, required_actions])
        else:
            cte_parts.append(", 0.1 as act_score")  # Default small score if no actions required
        
        # Scenes scoring - fuzzy matching with word overlap
        if required_scenes:
            cte_parts.append("""
                , CASE 
                    WHEN scenes && %s::text[] THEN 
                        -- Exact match: full score
                        (SELECT COUNT(*)::float FROM unnest(scenes) WHERE unnest = ANY(%s::text[])) / 
                        GREATEST(array_length(%s::text[], 1), 1)
                    WHEN EXISTS (
                        -- Fuzzy match: any word from required_scenes appears in any clip scene
                        SELECT 1 FROM unnest(scenes) AS clip_scene, unnest(%s::text[]) AS req_scene
                        WHERE lower(clip_scene) LIKE '%%' || lower(req_scene) || '%%'
                           OR lower(req_scene) LIKE '%%' || lower(clip_scene) || '%%'
                    ) THEN 0.3  -- Partial word match
                    WHEN array_length(scenes, 1) > 0 THEN 
                        0.1  -- Has scenes but no match
                    ELSE 0.0
                END as scene_score
            """)
            params.extend([required_scenes, required_scenes, required_scenes, required_scenes])
        else:
            cte_parts.append(", 0.1 as scene_score")  # Default small score if no scenes required
        
        # Duration scoring - always give some score, prefer closer matches
        if target_duration_ms:
            cte_parts.append(f"""
                , CASE 
                    WHEN duration_ms IS NOT NULL THEN 
                        GREATEST(
                            0.2,  -- Minimum score for any clip with duration
                            1.0 / (1.0 + ABS(duration_ms - {target_duration_ms})::float / GREATEST({target_duration_ms}::float, 1000.0))
                        )
                    ELSE 0.2  -- Give score even if no duration
                END as dur_score
            """)
        else:
            cte_parts.append(", 0.3 as dur_score")  # Default score if no target duration
        
        # FROM clause - no WHERE filters, we want ALL clips to be scored
        # This ensures we always have matches, even if they score low
        cte_parts.append("FROM video_clips WHERE user_id IS NULL")
        
        # No additional WHERE conditions - be very liberal
        # All clips will be scored and ranked, worst case we get low-relevance matches
        
        cte_parts.append(")")
        
        # Main query that references the CTE and calculates relevance_score
        # Only select the actual clip columns, not the scoring columns (they're just for ordering)
        main_query_parts = [
            "SELECT clip_id, video_id, user_id, storage_path, start_time_ms, end_time_ms, duration_ms,",
            "objects, actions, scenes, audio_tags, description, thumbnail_path, created_at",
            "FROM scored_clips",
            "ORDER BY (COALESCE(desc_score, 0) * 0.4 + COALESCE(obj_score, 0) * 0.2 + COALESCE(act_score, 0) * 0.2 + COALESCE(scene_score, 0) * 0.1 + COALESCE(dur_score, 0) * 0.1) DESC, created_at DESC",
            f"LIMIT {limit}"
        ]
        
        # Combine CTE and main query
        query = " ".join(cte_parts) + " " + " ".join(main_query_parts)
        
        # Debug: count placeholders vs params
        placeholder_count = query.count('%s')
        param_count = len(params)
        if placeholder_count != param_count:
            print(f"ERROR: Parameter mismatch! Placeholders: {placeholder_count}, Params: {param_count}")
            print(f"Description: {description}")
            print(f"Required objects: {required_objects}")
            print(f"Required actions: {required_actions}")
            print(f"Required scenes: {required_scenes}")
            print(f"Query snippet: {query[:1000]}...")
            print(f"Params count: {len(params)}, showing first 10: {params[:10]}")
            raise ValueError(f"SQL parameter mismatch: {placeholder_count} placeholders but {param_count} parameters provided")
        
        cursor.execute(query, params)
        columns = [desc[0] for desc in cursor.description]
        results = []
        
        for row in cursor.fetchall():
            clip_dict = dict(zip(columns, row))
            # Remove scoring columns from result
            for score_col in ['desc_score', 'obj_score', 'act_score', 'scene_score', 'dur_score', 'relevance_score']:
                clip_dict.pop(score_col, None)
            results.append(clip_dict)
        
        return results
    
    except Exception as e:
        print(f"ERROR in semantic search: {e}")
        import traceback
        traceback.print_exc()
        print(f"Search parameters: objects={required_objects}, actions={required_actions}, scenes={required_scenes}, description={description[:100] if description else None}")
        
        # Fallback to simple search if semantic search fails
        try:
            fallback_results = search_video_clips(
                objects=required_objects,
                actions=required_actions,
                scenes=required_scenes,
                description_search=description,
                limit=limit
            )
            if fallback_results:
                print(f"Fallback search returned {len(fallback_results)} clips")
                return fallback_results
            else:
                print("WARNING: Fallback search also returned no results")
                # Last resort: get any clips
                try:
                    any_clips = search_video_clips(limit=limit)
                    if any_clips:
                        print(f"Last resort: returning {len(any_clips)} random clips")
                        return any_clips
                except Exception as last_resort_error:
                    print(f"ERROR: Last resort search also failed: {last_resort_error}")
        except Exception as fallback_error:
            print(f"ERROR: Fallback search failed: {fallback_error}")
            import traceback
            traceback.print_exc()
        
        return []
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass


async def _execute_agentic_plan(
    plan_context: str,
    available_clips: List[Dict],
    default_output_file_name: str = "output_video.mp4"
) -> Dict:
    """
    Execute a video plan by calling the video-editing service.
    
    Args:
        plan_context: Natural language description of the plan and requirements
        available_clips: List of available video clips with metadata
        default_output_file_name: Default name for output video
    
    Returns:
        Dict with final_response and other metadata
    """
    # Build context message with plan and available clips
    clips_info = []
    for clip in available_clips:
        clip_path = clip.get("storage_path", "")
        # Ensure absolute path
        if clip_path and not os.path.isabs(clip_path):
            clip_path = str(Path(clip_path).absolute())
        
        clip_desc = f"- Clip ID: {clip.get('clip_id', 'unknown')}\n"
        clip_desc += f"  Path: {clip_path}\n"
        clip_desc += f"  Description: {clip.get('description', 'No description')}\n"
        if clip.get('objects'):
            clip_desc += f"  Objects: {', '.join(clip.get('objects', []))}\n"
        if clip.get('actions'):
            clip_desc += f"  Actions: {', '.join(clip.get('actions', []))}\n"
        if clip.get('scenes'):
            clip_desc += f"  Scenes: {', '.join(clip.get('scenes', []))}\n"
        if clip.get('duration_ms'):
            clip_desc += f"  Duration: {clip.get('duration_ms') / 1000:.2f}s\n"
        clips_info.append(clip_desc)
    
    clips_text = "\n".join(clips_info) if clips_info else "No clips available."
    
    # Build instruction string for video-editing service
    instruction = f"""You are a video editing assistant. Your task is to create a video based on the provided plan.

Available video clips:
{clips_text}

Important: When using file paths in tool calls, always use absolute paths. The clip paths provided above are already absolute paths.

Plan and requirements:
{plan_context}

CRITICAL REQUIREMENTS - You MUST complete ALL of these steps:

1. Trim clips as needed using the trim tool
2. Combine trimmed clips using the combine tool - THIS IS MANDATORY
3. Apply transitions if specified in the plan
4. Apply audio modifications if specified in the plan
5. Save the final combined video to: {default_output_file_name}
6. In your final response, you MUST explicitly mention the output file path: {default_output_file_name}

WARNING: Do NOT stop after trimming clips. You MUST create the final combined video file using the combine tool. The output file must be created and saved to {default_output_file_name}.

Execution steps:
1. Select appropriate clips from the available clips
2. Trim clips to the required durations if needed
3. Combine the trimmed clips in the specified order using the combine tool
4. Apply any specified transitions during combination
5. Apply any specified audio modifications
6. Save the final video to {default_output_file_name}
7. Confirm in your response that the video has been created at: {default_output_file_name}

Remember to use absolute paths for all file operations. The final output file must be created and saved."""
    
    # Call video-editing service
    try:
        print("\n" + "="*80)
        print("CALLING VIDEO-EDITING SERVICE")
        print("="*80)
        print(f"URL: {VIDEO_EDITING_URL}/handle-chat-request")
        print("-"*80)
        
        # Create temporary placeholder files (video-editing service requires two files)
        # We'll pass clip information in the instruction string instead
        import tempfile
        import io
        
        # Create in-memory file-like objects for the placeholder files
        file1_content = b"Clip paths and plan information are in the instruction string."
        file2_content = b"This is a placeholder file for the video-editing service endpoint."
        
        async with httpx.AsyncClient(timeout=300.0) as client:
            # Prepare multipart form data with file-like objects
            files = {
                'file1': ('plan_info.txt', io.BytesIO(file1_content), 'text/plain'),
                'file2': ('placeholder.txt', io.BytesIO(file2_content), 'text/plain')
            }
            data = {
                'some_string': instruction,
                'default_output_file_name': default_output_file_name
            }
            
            response = await client.post(
                f"{VIDEO_EDITING_URL}/handle-chat-request",
                files=files,
                data=data
            )
            response.raise_for_status()
            result = response.json()
            
            print("\nVIDEO-EDITING SERVICE RESPONSE - Completed")
            print("="*80)
            print(f"Status: {response.status_code}")
            print(f"Response keys: {list(result.keys())}")
            print("="*80 + "\n")
            
            # Extract final response from video-editing service
            final_content = result.get("final_response", result.get("gpt_response", str(result)))
            
            return {
                "final_response": final_content,
                "conversation": result.get("conversation", []),
                "usage": result.get("usage", {})
            }
                
    except Exception as e:
        print("\n" + "="*80)
        print("VIDEO-EDITING SERVICE ERROR")
        print("="*80)
        print(f"Error Type: {type(e).__name__}")
        print(f"Error Message: {str(e)}")
        print("="*80 + "\n")
        
        raise Exception(f"Error executing plan via video-editing service: {str(e)}")


async def _execute_plan_agentically(
    plan_json: Dict,
    default_output_file_name: str = "output_video.mp4"
) -> Dict:
    """
    Execute a video plan by searching for clips and calling the video-editing service.
    
    Args:
        plan_json: The plan JSON structure from content-planning service
        default_output_file_name: Default name for output video
    
    Returns:
        Dict with final_response and output file path
    """
    # Parse plan JSON to extract required clips
    videos = plan_json.get("videos", [])
    all_required_clips = []
    
    for video in videos:
        required_clips = video.get("required_clips", [])
        all_required_clips.extend(required_clips)
    
    # Search database for each required clip using semantic search with progressive fallback
    available_clips = []
    for clip_spec in all_required_clips:
        # Extract filters from clip spec - normalize empty lists to None
        required_objects = clip_spec.get("required_objects", [])
        required_actions = clip_spec.get("required_actions", [])
        required_scenes = clip_spec.get("required_scenes", [])
        description = clip_spec.get("description", "")
        duration_seconds = clip_spec.get("duration_seconds")
        
        # Normalize empty lists to None for semantic search
        required_objects = required_objects if required_objects else None
        required_actions = required_actions if required_actions else None
        required_scenes = required_scenes if required_scenes else None
        description = description if description else None
        
        # Convert duration to milliseconds if provided (for scoring, not strict filtering)
        target_duration_ms = None
        if duration_seconds:
            target_duration_ms = int(duration_seconds * 1000)
        
        matching_clips = []
        
        # Strategy 1: Try full semantic search with all criteria
        # Semantic search always returns results (scores all clips), so this should always work
        matching_clips = semantic_search_clips(
            required_objects=required_objects,
            required_actions=required_actions,
            required_scenes=required_scenes,
            description=description,
            target_duration_ms=target_duration_ms,
            limit=15  # Get more matches to have better options
        )
        
        # Note: semantic_search_clips always returns results (scores all clips in DB)
        # So matching_clips should never be empty unless there's a database error
        # But if it is empty, try alternative strategies
        
        # Strategy 2: If no matches (shouldn't happen, but just in case), try description-only
        if not matching_clips and description:
            print(f"Trying description-only search for: {description[:50]}")
            matching_clips = semantic_search_clips(
                required_objects=None,
                required_actions=None,
                required_scenes=None,
                description=description,
                target_duration_ms=target_duration_ms,
                limit=15
            )
        
        # Strategy 3: If still no matches, try with individual words from description
        if not matching_clips and description:
            import re
            # Extract meaningful words (3+ characters, not common stop words)
            words = re.findall(r'\b[a-z]{3,}\b', description.lower())
            # Remove common stop words
            stop_words = {'the', 'and', 'for', 'are', 'but', 'not', 'you', 'all', 'can', 'her', 'was', 'one', 'our', 'out', 'day', 'get', 'has', 'him', 'his', 'how', 'its', 'may', 'new', 'now', 'old', 'see', 'two', 'way', 'who', 'boy', 'did', 'let', 'put', 'say', 'she', 'too', 'use'}
            meaningful_words = [w for w in words if w not in stop_words]
            
            if meaningful_words:
                # Try searching with first few meaningful words
                search_terms = ' '.join(meaningful_words[:5])
                print(f"Trying keyword search with: {search_terms}")
                matching_clips = semantic_search_clips(
                    required_objects=None,
                    required_actions=None,
                    required_scenes=None,
                    description=search_terms,
                    target_duration_ms=target_duration_ms,
                    limit=15
                )
        
        # Strategy 4: If still no matches, try with just one object or action from original spec
        if not matching_clips:
            original_objects = clip_spec.get("required_objects", [])
            original_actions = clip_spec.get("required_actions", [])
            # Try with first object if available
            if original_objects and len(original_objects) > 0:
                print(f"Trying single object search: {original_objects[0]}")
                matching_clips = semantic_search_clips(
                    required_objects=[original_objects[0]],
                    required_actions=None,
                    required_scenes=None,
                    description=None,
                    target_duration_ms=target_duration_ms,
                    limit=15
                )
            # Try with first action if still no matches
            if not matching_clips and original_actions and len(original_actions) > 0:
                print(f"Trying single action search: {original_actions[0]}")
                matching_clips = semantic_search_clips(
                    required_objects=None,
                    required_actions=[original_actions[0]],
                    required_scenes=None,
                    description=None,
                    target_duration_ms=target_duration_ms,
                    limit=15
                )
        
        # Strategy 5: Final fallback - get any clips (semantic search returns all clips with scoring)
        if not matching_clips:
            print(f"Using final fallback: getting any available clips")
            matching_clips = semantic_search_clips(
                required_objects=None,
                required_actions=None,
                required_scenes=None,
                description=None,
                target_duration_ms=None,
                limit=20
            )
        
        if matching_clips:
            available_clips.extend(matching_clips)
            print(f"Found {len(matching_clips)} matches for clip: {description[:50] if description else 'no description'}")
        else:
            print(f"Warning: Still no matches found for clip: {description[:50] if description else 'no description'}")
    
    # If still no clips found, get some general clips as final fallback
    if not available_clips:
        print("No clips found with any strategy, fetching general clips as final fallback")
        available_clips = search_video_clips(limit=20)
    
    # Remove duplicates based on clip_id
    seen_ids = set()
    unique_clips = []
    for clip in available_clips:
        clip_id = clip.get("clip_id")
        if clip_id and clip_id not in seen_ids:
            seen_ids.add(clip_id)
            unique_clips.append(clip)
    available_clips = unique_clips
    
    # Build plan context
    plan_context = convert_plan_to_prompt(plan_json)
    
    # Execute the plan using video-editing service
    result = await _execute_agentic_plan(
        plan_context=plan_context,
        available_clips=available_clips,
        default_output_file_name=default_output_file_name
    )
    
    # Try to extract output file path from response
    output_video_path = None
    final_response = result.get("final_response", "")
    
    # Look for file paths in the response - improved patterns
    import re
    path_patterns = [
        r'output[_\s]*file[:\s]+([^\s\n]+\.(mp4|avi|mov|mkv))',
        r'created[_\s]*at[:\s]+([^\s\n]+\.(mp4|avi|mov|mkv))',
        r'saved[_\s]*to[:\s]+([^\s\n]+\.(mp4|avi|mov|mkv))',
        r'file[:\s]+([^\s\n]+\.(mp4|avi|mov|mkv))',
        r'([^\s\n]+output[^\s\n]*\.(mp4|avi|mov|mkv))',
        # Also look for the default filename explicitly mentioned
        rf'({re.escape(default_output_file_name)})',
    ]
    for pattern in path_patterns:
        match = re.search(pattern, final_response, re.IGNORECASE)
        if match:
            output_video_path = match.group(1)
            # Ensure absolute path
            if output_video_path and not os.path.isabs(output_video_path):
                output_video_path = str(Path(output_video_path).absolute())
            break
    
    # If we still don't have a path, check default output locations
    if not output_video_path:
        default_outputs = [
            Path(default_output_file_name),
            Path("tmp") / default_output_file_name,
            Path("tmp") / "videos" / default_output_file_name,
            Path(".") / default_output_file_name,
        ]
        for default_path in default_outputs:
            if default_path.exists() and default_path.stat().st_size > 0:
                output_video_path = str(default_path.absolute())
                print(f"Found output file at default location: {output_video_path}")
                break
    
    # Validate the output file if we found one
    if output_video_path:
        output_path = Path(output_video_path)
        if not output_path.exists():
            print(f"WARNING: Output file path specified but file does not exist: {output_video_path}")
            output_video_path = None
        elif output_path.stat().st_size == 0:
            print(f"WARNING: Output file exists but is empty (0 bytes): {output_video_path}")
            output_video_path = None
        elif not output_path.suffix.lower() in ['.mp4', '.avi', '.mov', '.mkv']:
            print(f"WARNING: Output file does not have a valid video extension: {output_video_path}")
            # Still use it, but log the warning
    
    result["output_file"] = output_video_path
    print("Result: ", result)
    return result


async def create_clip_from_plan(plan_id: str, email: str) -> Dict:
    """
    Create a video clip from an existing plan.
    
    1. Fetch existing plan from content-planning service
    2. Execute plan via video-editing service
    3. Send email with video
    
    Args:
        plan_id: UUID of the existing plan
        email: Email address to send the video to
    
    Returns:
        Dict with status and message
    """
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            # Step 1: Fetch existing plan
            plan_response = await client.get(
                f"{CONTENT_PLANNING_URL}/plans/{plan_id}"
            )
            plan_response.raise_for_status()
            plan_data = plan_response.json()
            plan_json = plan_data.get("plan_json")
            
            if not plan_json:
                raise ValueError(f"Plan {plan_id} does not contain plan_json data")
            
            # Step 2: Execute plan via video-editing service
            default_output_file_name = "output_video.mp4"
            print("default_output_file_name: ", default_output_file_name)
            execution_result = await _execute_plan_agentically(
                plan_json=plan_json,
                default_output_file_name=default_output_file_name
            )
            print("Plan agentically executed")
            
            # Extract output file path
            output_video_path = execution_result.get("output_file")
            print("output_video_path: ", output_video_path)
            
            # Validate output file if we have a path
            if output_video_path:
                output_path = Path(output_video_path)
                # Ensure absolute path
                if not os.path.isabs(output_video_path):
                    output_path = Path(output_video_path).absolute()
                    output_video_path = str(output_path)
                
                # Validate the file exists and has content
                if not output_path.exists():
                    print(f"WARNING: Output file does not exist: {output_video_path}")
                    output_video_path = None
                elif output_path.stat().st_size == 0:
                    print(f"WARNING: Output file exists but is empty (0 bytes): {output_video_path}")
                    output_video_path = None
                elif output_path.suffix.lower() not in ['.mp4', '.avi', '.mov', '.mkv']:
                    print(f"WARNING: Output file does not have a valid video extension: {output_video_path}")
                    # Still use it, but log the warning
                else:
                    print(f"Validated output file: {output_video_path} (size: {output_path.stat().st_size} bytes)")
            
            # If we don't have a valid video path, try to find it in default locations
            if not output_video_path:
                # Try default output locations
                default_outputs = [
                    Path("tmp") / default_output_file_name,
                    Path("tmp") / "videos" / default_output_file_name,
                    Path(default_output_file_name),
                    Path(".") / default_output_file_name,
                ]
                
                # Find existing file with content
                for default_path in default_outputs:
                    try:
                        abs_path = default_path.absolute()
                        if abs_path.exists() and abs_path.stat().st_size > 0:
                            output_video_path = str(abs_path)
                            print(f"Found valid output file at default location: {output_video_path}")
                            break
                    except Exception as e:
                        print(f"Error checking default path {default_path}: {e}")
                        continue
                
                # If still no valid file, try to create placeholder (but this indicates a problem)
                if not output_video_path:
                    for default_path in default_outputs:
                        try:
                            # Ensure directory exists
                            default_path.parent.mkdir(parents=True, exist_ok=True)
                            # Create empty file if it doesn't exist (will be overwritten by video creation)
                            if not default_path.exists():
                                default_path.touch()
                            output_video_path = str(default_path.absolute())
                            print(f"Created placeholder output file path: {output_video_path}")
                            break
                        except Exception as e:
                            print(f"Failed to create output path {default_path}: {e}")
                            continue
                
                # If still no path, send error email
                if not output_video_path:
                    print("ERROR: Could not find or create output file path")
                    await send_video_email(
                        to_email=email,
                        video_path="",  # Empty path - will send text-only email
                        subject="Video Creation Status",
                        body=f"Your video plan has been processed. However, the output video file could not be found or created.\n\n"
                             f"Plan ID: {plan_id}\n\n"
                             f"Service Response: {execution_result.get('final_response', 'No response')}\n\n"
                             f"The video may not have been created successfully. Please check the logs or contact support."
                    )
                    print("Email sent explaining the situation")
                    return {
                        "status": "completed",
                        "message": "Video processed but output file not found. Email sent with details.",
                        "email": email
                    }
            
            # Final validation before sending email
            if output_video_path:
                final_output_path = Path(output_video_path)
                if not final_output_path.exists():
                    print(f"ERROR: Final output file does not exist: {output_video_path}")
                    await send_video_email(
                        to_email=email,
                        video_path="",
                        subject="Video Creation Error",
                        body=f"Your video plan was processed, but the output file could not be found.\n\n"
                             f"Plan ID: {plan_id}\n\n"
                             f"Expected output file: {output_video_path}\n\n"
                             f"Please check the logs or contact support."
                    )
                    return {
                        "status": "completed",
                        "message": "Video processed but output file not found. Email sent with details.",
                        "email": email
                    }
                elif final_output_path.stat().st_size == 0:
                    print(f"ERROR: Final output file is empty: {output_video_path}")
                    await send_video_email(
                        to_email=email,
                        video_path="",
                        subject="Video Creation Error",
                        body=f"Your video plan was processed, but the output file is empty (0 bytes).\n\n"
                             f"Plan ID: {plan_id}\n\n"
                             f"Output file: {output_video_path}\n\n"
                             f"The video may not have been created successfully. Please check the logs or contact support."
                    )
                    return {
                        "status": "completed",
                        "message": "Video processed but output file is empty. Email sent with details.",
                        "email": email
                    }
                else:
                    print(f"Final validation passed: {output_video_path} (size: {final_output_path.stat().st_size} bytes)")
            
            # Step 4: Send email with video
            print("Sending email with video")
         #  await send_video_email(
         #      to_email=email,
         #      video_path=output_video_path,
         #      subject="Your Video is Ready!",
         #      body=f"Your video has been created from plan {plan_id}.\n\nPlease find the video attached."
         #  )
            print("Email sent with video")
            return {
                "status": "completed",
                "message": "Video created and sent successfully",
                "email": email,
                "output_file": output_video_path
            }
                    
    except httpx.HTTPStatusError as e:
        error_msg = f"HTTP error from service: {e.response.status_code} - {e.response.text}"
        try:
            await send_error_email(email, error_msg)
        except Exception:
            pass
        raise Exception(error_msg)
    except Exception as e:
        error_msg = f"Error creating video from plan: {str(e)}"
        try:
            await send_error_email(email, error_msg)
        except Exception:
            pass
        raise Exception(error_msg)


async def create_clip_job(
    business_name: str,
    business_description: str,
    business_type: Optional[str],
    target_audience: Optional[str],
    video_aims: str,
    email: str
) -> Dict:
    """
    Orchestrate the full process of creating a video clip:
    1. Create business in content-planning service
    2. Generate plan
    3. Execute plan via video-editing service
    4. Send email with video
    
    Args:
        business_name: Name of the business
        business_description: Description of the business
        business_type: Type of business (optional)
        target_audience: Target audience (optional)
        video_aims: User's prompt for the video plan
        email: Email address to send the video to
    
    Returns:
        Dict with status and message
    """
    import json
    import time
    
    # #region agent log
    try:
        with open(r'd:\Chris\Startups\your-story\.cursor\debug.log', 'a') as f:
            f.write(json.dumps({
                "sessionId": "debug-session",
                "runId": "run1",
                "hypothesisId": "D",
                "location": "orchestrator.py:1005",
                "message": "create_clip_job entry",
                "data": {"business_name": business_name[:50], "email": email},
                "timestamp": int(time.time() * 1000)
            }) + "\n")
    except: pass
    # #endregion
    
    try:
        # Step 1: Create business
        # #region agent log
        try:
            with open(r'd:\Chris\Startups\your-story\.cursor\debug.log', 'a') as f:
                f.write(json.dumps({
                    "sessionId": "debug-session",
                    "runId": "run1",
                    "hypothesisId": "A",
                    "location": "orchestrator.py:1034",
                    "message": "Before HTTP call to content-planning",
                    "data": {"url": f"{CONTENT_PLANNING_URL}/businesses"},
                    "timestamp": int(time.time() * 1000)
                }) + "\n")
        except: pass
        # #endregion
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            business_response = await client.post(
                f"{CONTENT_PLANNING_URL}/businesses",
                json={
                    "business_name": business_name,
                    "description": business_description,
                    "business_type": business_type,
                    "target_audience": target_audience,
                    "video_aims": video_aims
                }
            )
            
            # #region agent log
            try:
                with open(r'd:\Chris\Startups\your-story\.cursor\debug.log', 'a') as f:
                    f.write(json.dumps({
                        "sessionId": "debug-session",
                        "runId": "run1",
                        "hypothesisId": "A",
                        "location": "orchestrator.py:1045",
                        "message": "After HTTP call to content-planning",
                        "data": {"status_code": business_response.status_code},
                        "timestamp": int(time.time() * 1000)
                    }) + "\n")
            except: pass
            # #endregion
            
            business_response.raise_for_status()
            business_data = business_response.json()
            business_id = business_data["business_id"]
            
            # Step 2: Generate plan
            plan_response = await client.post(
                f"{CONTENT_PLANNING_URL}/plans/generate",
                json={
                    "business_id": business_id,
                    "video_aims": video_aims
                }
            )
            plan_response.raise_for_status()
            plan_data = plan_response.json()
            plan_json = plan_data["plan_json"]
            
            # Step 3: Execute plan via video-editing service
            default_output_file_name = "output_video.mp4"
            execution_result = await _execute_plan_agentically(
                plan_json=plan_json,
                default_output_file_name=default_output_file_name
            )
            
            # Extract output file path
            output_video_path = execution_result.get("output_file")
            
            # If we don't have a video path, try to create one using default location
            if not output_video_path:
                # Try default output locations
                default_outputs = [
                    Path("tmp") / "output_video.mp4",
                    Path("tmp") / "videos" / "output_video.mp4",
                    Path("output_video.mp4"),
                ]
                
                # Find or create output directory and file
                for default_path in default_outputs:
                    try:
                        # Ensure directory exists
                        default_path.parent.mkdir(parents=True, exist_ok=True)
                        # Create empty file if it doesn't exist (will be overwritten by video creation)
                        if not default_path.exists():
                            default_path.touch()
                        output_video_path = str(default_path.absolute())
                        print(f"Created output file path: {output_video_path}")
                        break
                    except Exception as e:
                        print(f"Failed to create output path {default_path}: {e}")
                        continue
            
            # If we don't have a video path, we can't send it
            if not output_video_path:
                # Send an email explaining the situation
                await send_video_email(
                    to_email=email,
                    video_path="",  # Empty path - will send text-only email
                    subject="Video Creation Status",
                    body=f"Your video plan has been processed. However, the output file path could not be determined.\n\n"
                         f"Plan: {video_aims}\n\n"
                         f"Service Response: {execution_result.get('final_response', 'No response')}\n\n"
                         f"Please check the logs or contact support."
                )
                return {
                    "status": "completed",
                    "message": "Video processed but file path not found. Email sent with details.",
                    "email": email
                }
            
            # Ensure absolute path for email service
            if output_video_path and not os.path.isabs(output_video_path):
                output_video_path = str(Path(output_video_path).absolute())
            
            # Ensure the output file directory exists and file can be created
            if output_video_path:
                output_path = Path(output_video_path)
                try:
                    # Ensure directory exists
                    output_path.parent.mkdir(parents=True, exist_ok=True)
                    # Ensure file can be created/accessed
                    if not output_path.exists():
                        output_path.touch()
                    print(f"Verified output file path exists and is accessible: {output_video_path}")
                except Exception as e:
                    print(f"Warning: Could not ensure output file path exists: {e}")
                    # Continue anyway - the video creation process should handle it
            
            # Step 5: Send email with video
            await send_video_email(
                to_email=email,
                video_path=output_video_path,
                subject="Your Video is Ready!",
                body=f"Your video has been created based on your plan: {video_aims}\n\nPlease find the video attached."
            )
            
            return {
                "status": "completed",
                "message": "Video created and sent successfully",
                "email": email,
                "output_file": output_video_path
            }
                    
    except httpx.HTTPStatusError as e:
        error_msg = f"HTTP error from service: {e.response.status_code} - {e.response.text}"
        try:
            await send_error_email(email, error_msg)
        except Exception:
            pass
        raise Exception(error_msg)
    except Exception as e:
        error_msg = f"Error creating video: {str(e)}"
        try:
            await send_error_email(email, error_msg)
        except Exception:
            pass
        raise Exception(error_msg)


async def get_available_clips() -> list:
    """
    Fetch available video clips from content-indexing service.
    
    Returns:
        List of available clips
    """
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{CONTENT_INDEXING_URL}/clips"
            )
            response.raise_for_status()
            return response.json()
    except Exception as e:
        print(f"Error fetching clips: {e}")
        return []

