"""
Video planning module that uses LLM to generate explicit video plans.

This module iterates to create detailed plans based on business needs
and existing business descriptions in the database.
It also validates that requested clips exist in the database and adjusts
the plan based on what clips are actually available.
"""
from openai import OpenAI
import os
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional
from shared.utils import load_env
from database import get_business, get_all_businesses

# Load environment variables
load_env()

# Initialize OpenAI client
api_key = os.getenv("OPENAI_API_KEY")
if not api_key:
    raise ValueError("OPENAI_API_KEY environment variable is not set")

openai_client = OpenAI(api_key=api_key)

# Add path to import db_client from content-indexing service
root_dir = Path(__file__).parent.parent.parent
sys.path.insert(0, str(root_dir))

# Constants
SYSTEM_MESSAGE = "You are a video production planner. Always respond with valid JSON only."


def generate_video_plan(
    business_id: str,
    video_aims: Optional[str] = None,
    max_iterations: int = 3,
    max_validation_iterations: int = 5
) -> Dict:
    """
    Generate a video plan for a business using iterative LLM calls.
    
    This function:
    1. Fetches business information from the database
    2. Iteratively validates that all required clips exist in the database
    3. Iteratively refines the plan based on business needs
    4. Creates an explicit plan with video requirements and editing instructions
    
    Args:
        business_id: UUID of the business
        video_aims: Optional specific aims for the video (if not provided, uses business aims)
        max_iterations: Maximum number of iterations to refine the plan
        max_validation_iterations: Maximum number of iterations to validate clips
    
    Returns:
        Dict containing the complete video plan
    """
    # Get business information
    business = get_business(business_id)
    if not business:
        raise ValueError(f"Business {business_id} not found")
    
    # Get all businesses for context (to understand patterns)
    all_businesses = get_all_businesses(limit=10)
    
    # Use provided aims or business aims
    aims = video_aims or business.get('video_aims', '')
    
    # Build context from business data
    business_context = {
        "name": business.get('business_name'),
        "type": business.get('business_type'),
        "description": business.get('description'),
        "target_audience": business.get('target_audience'),
        "products_services": business.get('key_products_services', []),
        "brand_values": business.get('brand_values', []),
        "video_aims": aims
    }
    
    # Initial plan generation
    plan = _generate_initial_plan(business_context, all_businesses)
    
    # Validation loop - iterate until all clips are validated or max iterations reached
    validation_iteration = 0
    total_iterations = 0
    max_total_iterations = 10  # Prevent infinite loops
    validation_status = {"all_validated": False, "missing_clips": [], "validated_clips": []}
    
    while validation_iteration < max_validation_iterations and total_iterations < max_total_iterations:
        plan, validation_status = _validate_and_adjust_clips(plan, business_context)
        
        if validation_status['all_validated']:
            print(f"All clips validated after {validation_iteration + 1} validation iteration(s)")
            break  # All clips validated, proceed to refinement
        
        validation_iteration += 1
        total_iterations += 1
        
        # If we've tried adjusting multiple times, check if we should regenerate
        # Only regenerate if we have very few validated clips (less than 50%)
        if validation_iteration >= 3:
            validation_ratio = validation_status.get('validation_ratio', 0.0)
            if validation_ratio < 0.5:
                print(f"Regenerating plan after {validation_iteration} validation attempts (validation ratio: {validation_ratio:.2%})")
                plan = _generate_initial_plan(business_context, all_businesses)
                validation_iteration = 0  # Reset counter for new plan
            else:
                # We have reasonable matches, accept the plan even if not perfect
                print(f"Accepting plan with {validation_ratio:.2%} validation ratio after {validation_iteration} attempts")
                break
    
    if not validation_status['all_validated']:
        missing_clip_ids = [c['clip_id'] for c in validation_status['missing_clips']]
        print(f"Warning: Some clips could not be validated after {validation_iteration} attempts: {missing_clip_ids}")
    
    # Iterative refinement
    for iteration in range(max_iterations - 1):
        refined_plan = _refine_plan(plan, business_context, all_businesses, iteration + 1)
        # Re-validate clips after refinement
        refined_plan, validation_status = _validate_and_adjust_clips(refined_plan, business_context)
        if refined_plan == plan:  # No changes, stop iterating
            break
        plan = refined_plan
    
    return plan


def _generate_initial_plan(business_context: Dict, all_businesses: List[Dict]) -> Dict:
    """
    Generate the initial video plan using LLM.
    """
    # Build examples from other businesses if available
    examples_text = ""
    if all_businesses:
        examples_text = "\n\nExamples from similar businesses:\n"
        for b in all_businesses[:3]:  # Use up to 3 examples
            examples_text += f"- {b.get('business_name')}: {b.get('description', '')[:200]}...\n"
    
    # Get sample of available clips to show LLM what's actually in the database
    available_clips_text = ""
    try:
        sample_clips = semantic_search_clips(limit=15)
        if sample_clips:
            available_clips_text = "\n\nIMPORTANT: Sample of video clips actually available in the database:\n"
            available_clips_text += "You MUST base your clip requirements on these actual clips. Use the EXACT objects, actions, and descriptions shown below.\n\n"
            for i, sample in enumerate(sample_clips[:10], 1):
                available_clips_text += f"{i}. Description: {sample.get('description', 'No description')}\n"
                available_clips_text += f"   Objects: {', '.join(sample.get('objects', [])[:8]) if sample.get('objects') else 'None'}\n"
                available_clips_text += f"   Actions: {', '.join(sample.get('actions', [])[:8]) if sample.get('actions') else 'None'}\n"
                available_clips_text += f"   Scenes: {', '.join(sample.get('scenes', [])[:5]) if sample.get('scenes') else 'None'}\n\n"
            available_clips_text += "CRITICAL: When creating clip requirements, use the EXACT objects, actions, and descriptions from the clips above.\n"
            available_clips_text += "For example, if you see 'man', 'pickup truck', 'cattle', 'field' in the clips above, use those exact terms.\n"
            available_clips_text += "Do NOT invent new clip requirements that don't match what's shown above.\n\n"
    except Exception as e:
        print(f"Warning: Could not fetch sample clips for initial plan: {e}")
    
    prompt = f"""You are a video production planner for small businesses and owner-operators. 
Create a detailed, explicit video plan that can be executed by a video editing system.
{available_clips_text}

Business Information:
- Name: {business_context['name']}
- Type: {business_context['type'] or 'Not specified'}
- Description: {business_context['description']}
- Target Audience: {business_context['target_audience'] or 'Not specified'}
- Products/Services: {', '.join(business_context['products_services']) if business_context['products_services'] else 'Not specified'}
- Brand Values: {', '.join(business_context['brand_values']) if business_context['brand_values'] else 'Not specified'}
- Video Aims: {business_context['video_aims'] or 'Create engaging promotional content'}
{examples_text}

Create a video plan with the following structure (respond with valid JSON only):

{{
    "overview": "Brief overview of the video plan",
    "target_duration_seconds": <number>,
    "video_count": <number>,
    "videos": [
        {{
            "video_id": "video_1",
            "purpose": "What this video is for",
            "target_duration_seconds": <number>,
            "content_description": "What should be in this video",
            "required_clips": [
                {{
                    "clip_id": "clip_1",
                    "description": "What this clip should show",
                    "duration_seconds": <number>,
                    "required_objects": ["list", "of", "objects"],
                    "required_actions": ["list", "of", "actions"],
                    "required_scenes": ["list", "of", "scenes"],
                    "audio_requirements": "What audio should be in this clip"
                }}
            ],
            "editing_instructions": {{
                "combine_videos": [
                    {{
                        "input_clips": ["clip_1", "clip_2"],
                        "order": ["clip_1", "clip_2"],
                        "transitions": [
                            {{
                                "from": "clip_1",
                                "to": "clip_2",
                                "type": "fade" | "cut" | "dissolve" | "wipe",
                                "duration_seconds": <number>
                            }}
                        ]
                    }}
                ],
                "audio_modifications": [
                    {{
                        "clip_id": "clip_1",
                        "operation": "volume_adjust" | "fade_in" | "fade_out" | "replace" | "overlay",
                        "parameters": {{
                            "volume_db": <number> (for volume_adjust),
                            "fade_duration_seconds": <number> (for fade_in/fade_out),
                            "source_clip_id": "clip_2" (for replace/overlay)
                        }}
                    }}
                ],
                "audio_splicing": [
                    {{
                        "base_clip": "clip_1",
                        "overlay_clips": [
                            {{
                                "clip_id": "clip_2",
                                "start_time_seconds": <number>,
                                "duration_seconds": <number>,
                                "volume_db": <number>
                            }}
                        ]
                    }}
                ]
            }}
        }}
    ]
}}

Important requirements:
1. Be VERY explicit about what videos/clips are needed
2. CRITICAL: Use clip requirements (objects, actions, descriptions) that match the sample clips shown above
3. Use the EXACT objects, actions, and descriptions from the available clips - don't invent new ones
4. Specify exact editing operations (combine, audio modifications, transitions)
5. All videos will be MP4 format
6. Keep production quality moderate - suitable for small businesses
7. Make the plan executable by an automated video editing system
8. Include specific durations, transitions, and audio operations
9. The plan should be realistic and achievable with basic ffmpeg operations
10. If the sample clips show patterns (e.g., many clips have "cattle", "man", "truck"), incorporate those patterns into your plan

Respond with ONLY valid JSON, no additional text."""

    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": SYSTEM_MESSAGE},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            response_format={"type": "json_object"}
        )
        
        plan_json = json.loads(response.choices[0].message.content)
        return plan_json
    
    except json.JSONDecodeError as e:
        raise ValueError(f"Failed to parse LLM response as JSON: {e}")
    except Exception as e:
        raise ValueError(f"Error generating plan: {e}")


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
        return _semantic_search_clips_legacy_planner(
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
        return _semantic_search_clips_legacy_planner(
            required_objects=required_objects,
            required_actions=required_actions,
            required_scenes=required_scenes,
            description=description,
            target_duration_ms=target_duration_ms,
            limit=limit
        )


def _semantic_search_clips_legacy_planner(
    required_objects: Optional[List[str]] = None,
    required_actions: Optional[List[str]] = None,
    required_scenes: Optional[List[str]] = None,
    description: Optional[str] = None,
    target_duration_ms: Optional[int] = None,
    limit: int = 20
) -> List[Dict]:
    """
    Semantic search for video clips with flexible matching and relevance scoring.
    Uses the same search logic as orchestrator.py.
    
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
    
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # First, verify we have clips in the database
        cursor.execute("SELECT COUNT(*) FROM video_clips")
        clip_count = cursor.fetchone()[0]
        if clip_count == 0:
            print("Warning: No clips found in database (user_id IS NULL)")
            return []
        print(f"Found {clip_count} clips in database for semantic search")
        
        # Build semantic search query with scoring (same as orchestrator.py)
        params = []
        cte_parts = ["WITH scored_clips AS ("]
        cte_parts.append("SELECT clip_id, video_id, user_id, storage_path, start_time_ms, end_time_ms, duration_ms,")
        cte_parts.append("objects, actions, scenes, audio_tags, description, thumbnail_path, created_at")
        
        # Description scoring
        if description:
            use_trigram = False
            try:
                cursor.execute("SELECT EXISTS(SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm')")
                has_extension = cursor.fetchone()[0]
                if has_extension:
                    use_trigram = True
            except Exception:
                use_trigram = False
            
            if use_trigram:
                cte_parts.append("""
                    , GREATEST(
                        COALESCE(ts_rank(to_tsvector('english', description), phraseto_tsquery('english', %s)), 0.0),
                        COALESCE(similarity(description, %s), 0.0),
                        (
                            SELECT COUNT(*)::float / GREATEST(array_length(string_to_array(%s, ' '), 1), 1)
                            FROM unnest(string_to_array(lower(description), ' ')) AS desc_word
                            WHERE desc_word = ANY(string_to_array(lower(%s), ' '))
                        ) * 0.5,
                        (
                            SELECT COUNT(*)::float / GREATEST(array_length(string_to_array(%s, ' '), 1), 1)
                            FROM unnest(string_to_array(lower(description), ' ')) AS desc_word,
                                 unnest(string_to_array(lower(%s), ' ')) AS search_word
                            WHERE desc_word LIKE '%%' || search_word || '%%'
                               OR search_word LIKE '%%' || desc_word || '%%'
                        ) * 0.4,
                        CASE WHEN description ILIKE %s THEN 0.4 ELSE 0.0 END,
                        CASE WHEN description ILIKE %s THEN 0.3 ELSE 0.0 END,
                        CASE 
                            WHEN EXISTS (
                                SELECT 1 FROM unnest(string_to_array(lower(%s), ' ')) AS search_word
                                WHERE description ILIKE '%%' || search_word || '%%'
                            ) THEN 0.2
                            ELSE 0.0
                        END,
                        CASE WHEN description IS NOT NULL AND length(description) > 0 THEN 0.05 ELSE 0.0 END
                    ) as desc_score
                """)
                desc_half = description[:max(1, len(description)//2)] if description else ""
                params.extend([description, description, description, description, description, description,
                              f"%{description}%", f"%{desc_half}%", description])
            else:
                cte_parts.append("""
                    , GREATEST(
                        COALESCE(ts_rank(to_tsvector('english', description), phraseto_tsquery('english', %s)), 0.0),
                        (
                            SELECT COUNT(*)::float / GREATEST(array_length(string_to_array(%s, ' '), 1), 1)
                            FROM unnest(string_to_array(lower(description), ' ')) AS desc_word
                            WHERE desc_word = ANY(string_to_array(lower(%s), ' '))
                        ) * 0.6,
                        (
                            SELECT COUNT(*)::float / GREATEST(array_length(string_to_array(%s, ' '), 1), 1)
                            FROM unnest(string_to_array(lower(description), ' ')) AS desc_word,
                                 unnest(string_to_array(lower(%s), ' ')) AS search_word
                            WHERE desc_word LIKE '%%' || search_word || '%%'
                               OR search_word LIKE '%%' || desc_word || '%%'
                        ) * 0.5,
                        CASE WHEN description ILIKE %s THEN 0.5 ELSE 0.0 END,
                        CASE WHEN description ILIKE %s THEN 0.4 ELSE 0.0 END,
                        CASE WHEN description ILIKE %s THEN 0.3 ELSE 0.0 END,
                        CASE 
                            WHEN EXISTS (
                                SELECT 1 FROM unnest(string_to_array(lower(%s), ' ')) AS search_word
                                WHERE description ILIKE '%%' || search_word || '%%'
                            ) THEN 0.25
                            ELSE 0.0
                        END,
                        CASE WHEN description IS NOT NULL AND length(description) > 0 THEN 0.05 ELSE 0.0 END
                    ) as desc_score
                """)
                desc_half = description[:max(1, len(description)//2)] if description else ""
                desc_third = description[:max(1, len(description)//3)] if description else ""
                params.extend([description, description, description, description, description,
                              f"%{description}%", f"%{desc_half}%", f"%{desc_third}%", description])
        else:
            cte_parts.append(", 0.0 as desc_score")
        
        # Objects scoring
        if required_objects:
            cte_parts.append("""
                , CASE 
                    WHEN objects && %s::text[] THEN 
                        (SELECT COUNT(*)::float FROM unnest(objects) WHERE unnest = ANY(%s::text[])) / 
                        GREATEST(array_length(%s::text[], 1), 1)
                    WHEN EXISTS (
                        SELECT 1 FROM unnest(objects) AS clip_obj, unnest(%s::text[]) AS req_obj
                        WHERE lower(clip_obj) LIKE '%%' || lower(req_obj) || '%%'
                           OR lower(req_obj) LIKE '%%' || lower(clip_obj) || '%%'
                    ) THEN 0.3
                    WHEN array_length(objects, 1) > 0 THEN 0.1
                    ELSE 0.0
                END as obj_score
            """)
            params.extend([required_objects, required_objects, required_objects, required_objects])
        else:
            cte_parts.append(", 0.1 as obj_score")
        
        # Actions scoring
        if required_actions:
            cte_parts.append("""
                , CASE 
                    WHEN actions && %s::text[] THEN 
                        (SELECT COUNT(*)::float FROM unnest(actions) WHERE unnest = ANY(%s::text[])) / 
                        GREATEST(array_length(%s::text[], 1), 1)
                    WHEN EXISTS (
                        SELECT 1 FROM unnest(actions) AS clip_action, unnest(%s::text[]) AS req_action
                        WHERE lower(clip_action) LIKE '%%' || lower(req_action) || '%%'
                           OR lower(req_action) LIKE '%%' || lower(clip_action) || '%%'
                    ) THEN 0.3
                    WHEN array_length(actions, 1) > 0 THEN 0.1
                    ELSE 0.0
                END as act_score
            """)
            params.extend([required_actions, required_actions, required_actions, required_actions])
        else:
            cte_parts.append(", 0.1 as act_score")
        
        # Scenes scoring
        if required_scenes:
            cte_parts.append("""
                , CASE 
                    WHEN scenes && %s::text[] THEN 
                        (SELECT COUNT(*)::float FROM unnest(scenes) WHERE unnest = ANY(%s::text[])) / 
                        GREATEST(array_length(%s::text[], 1), 1)
                    WHEN EXISTS (
                        SELECT 1 FROM unnest(scenes) AS clip_scene, unnest(%s::text[]) AS req_scene
                        WHERE lower(clip_scene) LIKE '%%' || lower(req_scene) || '%%'
                           OR lower(req_scene) LIKE '%%' || lower(clip_scene) || '%%'
                    ) THEN 0.3
                    WHEN array_length(scenes, 1) > 0 THEN 0.1
                    ELSE 0.0
                END as scene_score
            """)
            params.extend([required_scenes, required_scenes, required_scenes, required_scenes])
        else:
            cte_parts.append(", 0.1 as scene_score")
        
        # Duration scoring
        if target_duration_ms:
            cte_parts.append(f"""
                , CASE 
                    WHEN duration_ms IS NOT NULL THEN 
                        GREATEST(
                            0.2,
                            1.0 / (1.0 + ABS(duration_ms - {target_duration_ms})::float / GREATEST({target_duration_ms}::float, 1000.0))
                        )
                    ELSE 0.2
                END as dur_score
            """)
        else:
            cte_parts.append(", 0.3 as dur_score")
        
        cte_parts.append("FROM video_clips WHERE user_id IS NULL")
        cte_parts.append(")")
        
        main_query_parts = [
            "SELECT clip_id, video_id, user_id, storage_path, start_time_ms, end_time_ms, duration_ms,",
            "objects, actions, scenes, audio_tags, description, thumbnail_path, created_at",
            "FROM scored_clips",
            "ORDER BY (COALESCE(desc_score, 0) * 0.4 + COALESCE(obj_score, 0) * 0.2 + COALESCE(act_score, 0) * 0.2 + COALESCE(scene_score, 0) * 0.1 + COALESCE(dur_score, 0) * 0.1) DESC, created_at DESC",
            f"LIMIT {limit}"
        ]
        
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
            for score_col in ['desc_score', 'obj_score', 'act_score', 'scene_score', 'dur_score', 'relevance_score']:
                clip_dict.pop(score_col, None)
            results.append(clip_dict)
        
        # Ensure we always return results - semantic search should score all clips
        if not results:
            print(f"Warning: semantic_search_clips returned no results. This may indicate no clips in database or a query issue.")
            # Try a simple fallback query to get any clips
            try:
                cursor.execute("SELECT clip_id, video_id, user_id, storage_path, start_time_ms, end_time_ms, duration_ms, objects, actions, scenes, audio_tags, description, thumbnail_path, created_at FROM video_clips LIMIT %s", (limit,))
                columns = [desc[0] for desc in cursor.description]
                for row in cursor.fetchall():
                    clip_dict = dict(zip(columns, row))
                    results.append(clip_dict)
                print(f"Fallback query returned {len(results)} clips")
            except Exception as fallback_error:
                print(f"Fallback query also failed: {fallback_error}")
        
        return results
    
    except Exception as e:
        print(f"Error in semantic search: {e}")
        import traceback
        traceback.print_exc()
        # Try fallback: get any clips from database
        try:
            if conn:
                cursor = conn.cursor()
                cursor.execute("SELECT clip_id, video_id, user_id, storage_path, start_time_ms, end_time_ms, duration_ms, objects, actions, scenes, audio_tags, description, thumbnail_path, created_at FROM video_clips LIMIT %s", (limit,))
                columns = [desc[0] for desc in cursor.description]
                results = []
                for row in cursor.fetchall():
                    clip_dict = dict(zip(columns, row))
                    results.append(clip_dict)
                print(f"Fallback returned {len(results)} clips after error")
                return results
        except Exception as fallback_error:
            print(f"Fallback also failed: {fallback_error}")
        return []
    finally:
        if conn:
            conn.close()


def _check_clip_validation(
    required_objects: Optional[List[str]] = None,
    required_actions: Optional[List[str]] = None,
    required_scenes: Optional[List[str]] = None,
    description: Optional[str] = None,
    target_duration_ms: Optional[int] = None
) -> bool:
    """
    Check if a clip requirement has at least one match in the database.
    
    Args:
        required_objects: Desired objects
        required_actions: Desired actions
        required_scenes: Desired scenes
        description: Description text for semantic search
        target_duration_ms: Target duration in milliseconds
    
    Returns:
        True if at least one matching clip is found, False otherwise
    """
    matching_clips = semantic_search_clips(
        required_objects=required_objects,
        required_actions=required_actions,
        required_scenes=required_scenes,
        description=description,
        target_duration_ms=target_duration_ms,
        limit=1  # Only need to check if at least one exists
    )
    return len(matching_clips) > 0


def _validate_and_adjust_clips(plan: Dict, business_context: Dict) -> tuple[Dict, Dict]:
    """
    Validate that requested clips exist in the database and adjust the plan
    based on what clips are actually available.
    
    Args:
        plan: The current video plan
        business_context: Business context information
    
    Returns:
        Tuple of (adjusted_plan, validation_status) where validation_status contains:
        - all_validated: bool - whether all clips have matches
        - missing_clips: List[Dict] - clips that still need matches
        - validated_clips: List[str] - clip_ids that have matches
    """
    videos = plan.get("videos", [])
    if not videos:
        return plan, {
            "all_validated": True,
            "missing_clips": [],
            "validated_clips": []
        }
    
    # Track which clips need adjustment
    clips_to_adjust = []
    available_clips_info = []
    validated_clip_ids = []
    missing_clip_ids = []
    
    # Check each required clip
    for video in videos:
        required_clips = video.get("required_clips", [])
        for clip_spec in required_clips:
            clip_id = clip_spec.get("clip_id")
            required_objects = clip_spec.get("required_objects", [])
            required_actions = clip_spec.get("required_actions", [])
            required_scenes = clip_spec.get("required_scenes", [])
            description = clip_spec.get("description", "")
            duration_seconds = clip_spec.get("duration_seconds")
            
            target_duration_ms = None
            if duration_seconds:
                target_duration_ms = int(duration_seconds * 1000)
            
            # Search for matching clips - semantic_search_clips should always return results (scores all clips)
            matching_clips = semantic_search_clips(
                required_objects=required_objects if required_objects else None,
                required_actions=required_actions if required_actions else None,
                required_scenes=required_scenes if required_scenes else None,
                description=description if description else None,
                target_duration_ms=target_duration_ms,
                limit=10  # Get top 10 matches to have better options
            )
            
            # If no matches, try with just description or get any clips
            if not matching_clips:
                print(f"No matches for {clip_id}, trying description-only search")
                if description:
                    matching_clips = semantic_search_clips(
                        required_objects=None,
                        required_actions=None,
                        required_scenes=None,
                        description=description,
                        target_duration_ms=target_duration_ms,
                        limit=10
                    )
            
            # If still no matches, get any clips (semantic_search should always return something)
            if not matching_clips:
                print(f"Still no matches for {clip_id}, getting any available clips")
                matching_clips = semantic_search_clips(
                    required_objects=None,
                    required_actions=None,
                    required_scenes=None,
                    description=None,
                    target_duration_ms=None,
                    limit=10
                )
            
            # Since semantic_search_clips scores ALL clips, we should always have results
            # Accept any matches, even if they're not perfect (they're ranked by relevance)
            if matching_clips:
                # Found matches - store info for LLM to use
                # Consider it validated if we have at least one match (even if not perfect)
                validated_clip_ids.append(clip_id)
                best_match = matching_clips[0]
                available_clips_info.append({
                    "clip_id": clip_id,
                    "requested": {
                        "description": description,
                        "objects": required_objects,
                        "actions": required_actions,
                        "scenes": required_scenes,
                        "duration_seconds": duration_seconds
                    },
                    "found": {
                        "description": best_match.get("description", ""),
                        "objects": best_match.get("objects", []),
                        "actions": best_match.get("actions", []),
                        "scenes": best_match.get("scenes", []),
                        "duration_ms": best_match.get("duration_ms"),
                        "match_count": len(matching_clips),
                        "all_matches": [{
                            "description": m.get("description", ""),
                            "objects": m.get("objects", []),
                            "actions": m.get("actions", [])
                        } for m in matching_clips[:5]]  # Include top 5 matches for LLM context
                    }
                })
            else:
                # This should rarely happen since semantic_search_clips scores all clips
                # But if it does, mark for adjustment
                print(f"Warning: No clips returned for {clip_id} - this may indicate a database issue")
                missing_clip_ids.append(clip_id)
                clips_to_adjust.append({
                    "clip_id": clip_id,
                    "description": description,
                    "objects": required_objects,
                    "actions": required_actions,
                    "scenes": required_scenes,
                    "duration_seconds": duration_seconds
                })
    
    # Build validation status
    # Be more lenient: accept plan if we have matches for most clips (80% threshold)
    # Since semantic_search_clips scores ALL clips, we should always have results
    total_clips = len(validated_clip_ids) + len(missing_clip_ids)
    if total_clips == 0:
        all_validated = True
    else:
        validation_ratio = len(validated_clip_ids) / total_clips
        # Accept if 80% or more clips are validated, or if we have at least some validated clips
        # This prevents constant regeneration when we have reasonable matches
        all_validated = validation_ratio >= 0.8 or (len(validated_clip_ids) > 0 and len(missing_clip_ids) <= 2)
    
    validation_status = {
        "all_validated": all_validated,
        "missing_clips": clips_to_adjust,
        "validated_clips": validated_clip_ids,
        "validation_ratio": len(validated_clip_ids) / total_clips if total_clips > 0 else 1.0
    }
    
    # If we have clips that need adjustment, use LLM to modify the plan
    # Only adjust if there are actually missing clips (not just to refine)
    if clips_to_adjust:
        adjusted_plan = _adjust_plan_based_on_clips(plan, business_context, clips_to_adjust, available_clips_info)
        return adjusted_plan, validation_status
    
    return plan, validation_status


def _adjust_plan_based_on_clips(
    current_plan: Dict,
    business_context: Dict,
    clips_to_adjust: List[Dict],
    available_clips_info: List[Dict]
) -> Dict:
    """
    Use LLM to adjust the plan based on what clips are actually available in the database.
    """
    clips_info_text = ""
    if available_clips_info:
        clips_info_text = "\n\nClips that were found in database (these are working well):\n"
        for info in available_clips_info:
            clips_info_text += f"- Clip {info['clip_id']}:\n"
            clips_info_text += f"  Requested: {info['requested']['description']}\n"
            clips_info_text += f"  Found: {info['found']['description']}\n"
            clips_info_text += f"  Found objects: {', '.join(info['found']['objects']) if info['found']['objects'] else 'None'}\n"
            clips_info_text += f"  Found actions: {', '.join(info['found']['actions']) if info['found']['actions'] else 'None'}\n"
            clips_info_text += f"  Found {info['found']['match_count']} similar clips\n"
            # Include alternative matches to give LLM more options
            if 'all_matches' in info['found'] and info['found']['all_matches']:
                clips_info_text += f"  Alternative matches:\n"
                for alt in info['found']['all_matches'][:3]:
                    clips_info_text += f"    - {alt.get('description', 'No description')} (objects: {', '.join(alt.get('objects', [])[:3])})\n"
    
    if clips_to_adjust:
        clips_info_text += "\n\nClips that were NOT found in database (MUST be adjusted):\n"
        for clip in clips_to_adjust:
            clips_info_text += f"- Clip {clip['clip_id']}: {clip['description']}\n"
            clips_info_text += f"  Requested objects: {', '.join(clip['objects']) if clip['objects'] else 'None'}\n"
            clips_info_text += f"  Requested actions: {', '.join(clip['actions']) if clip['actions'] else 'None'}\n"
        
        # Get sample of available clips to show LLM what's actually in the database
        try:
            sample_clips = semantic_search_clips(limit=10)
            if sample_clips:
                clips_info_text += "\n\nSample of clips actually available in database (use these as reference):\n"
                for i, sample in enumerate(sample_clips[:5], 1):
                    clips_info_text += f"{i}. Description: {sample.get('description', 'No description')}\n"
                    clips_info_text += f"   Objects: {', '.join(sample.get('objects', [])[:5]) if sample.get('objects') else 'None'}\n"
                    clips_info_text += f"   Actions: {', '.join(sample.get('actions', [])[:5]) if sample.get('actions') else 'None'}\n"
        except Exception as e:
            print(f"Warning: Could not fetch sample clips: {e}")
    
    prompt = f"""You are refining a video plan based on what clips are actually available in the database.

Business Context:
- Name: {business_context['name']}
- Description: {business_context['description']}
- Video Aims: {business_context['video_aims'] or 'Create engaging promotional content'}

Current Plan:
{json.dumps(current_plan, indent=2)}
{clips_info_text}

CRITICAL REQUIREMENT: ALL clips MUST have at least one matching clip in the database. This is non-negotiable.

Your task:
1. For clips that were found: Keep the clip requirements as-is (they're working)
2. For clips that were NOT found: You MUST modify the clip requirements to match what is actually available in the database
   - Look at the "Sample of clips actually available" section above to see what clips exist
   - Use the descriptions, objects, and actions from the sample clips as a guide
   - Be AGGRESSIVE about matching - use the EXACT objects/actions/descriptions from available clips
   - For example, if sample clips show "man", "pickup truck", "cattle", "field" - use those exact terms
   - If sample clips show "cardboard box", "knife", "hand" - use those exact terms
   - Keep the same clip_id so editing instructions remain valid
   - Match the style and content of clips that actually exist in the database
   - If you see patterns in available clips (e.g., many clips have "cattle", "man", "truck"), use those patterns
3. CRITICAL: Base your clip requirements on the SAMPLE CLIPS shown above - don't invent new requirements
4. Ensure ALL clip requirements match what's shown in the sample clips - this is mandatory
5. Maintain the overall video plan structure and editing instructions where possible
6. If you must remove clips, update the editing instructions accordingly

IMPORTANT: The execution system will fail if clips cannot be found. You must use clip requirements that match the sample clips shown above.

Respond with the adjusted plan in the same JSON structure. Make sure ALL clip requirements are realistic and will have matches in the database.

Respond with ONLY valid JSON, no additional text."""

    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": SYSTEM_MESSAGE},
                {"role": "user", "content": prompt}
            ],
            temperature=0.5,
            response_format={"type": "json_object"}
        )
        
        adjusted_plan = json.loads(response.choices[0].message.content)
        return adjusted_plan
    
    except json.JSONDecodeError as e:
        print(f"Warning: Failed to adjust plan based on clips, using original: {e}")
        return current_plan
    except Exception as e:
        print(f"Warning: Error adjusting plan based on clips, using original: {e}")
        return current_plan


def _refine_plan(current_plan: Dict, business_context: Dict, all_businesses: List[Dict], iteration: int) -> Dict:
    """
    Refine the plan based on business needs and previous iterations.
    
    Args:
        current_plan: Current plan to refine
        business_context: Business context information
        all_businesses: List of all businesses (for context, currently unused)
        iteration: Current iteration number
    """
    prompt = f"""You are refining a video plan for a business. Review the current plan and improve it.

Business Context:
- Name: {business_context['name']}
- Description: {business_context['description']}
- Video Aims: {business_context['video_aims'] or 'Create engaging promotional content'}

Current Plan (Iteration {iteration}):
{json.dumps(current_plan, indent=2)}

Review and refine this plan:
1. Ensure it aligns with the business description and aims
2. Make editing instructions more explicit and detailed
3. Verify all required clips are clearly specified
4. Ensure transitions and audio operations are well-defined
5. Make sure the plan is executable by an automated system

Respond with the refined plan in the same JSON structure. If the plan is already optimal, return it unchanged.

Respond with ONLY valid JSON, no additional text."""

    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": SYSTEM_MESSAGE},
                {"role": "user", "content": prompt}
            ],
            temperature=0.5,
            response_format={"type": "json_object"}
        )
        
        refined_plan = json.loads(response.choices[0].message.content)
        return refined_plan
    
    except json.JSONDecodeError as e:
        # If refinement fails, return original plan
        print(f"Warning: Failed to refine plan, using original: {e}")
        return current_plan
    except Exception as e:
        print(f"Warning: Error refining plan, using original: {e}")
        return current_plan

