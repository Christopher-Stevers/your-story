"""
Video planning module that uses LLM to generate explicit video plans.

This module iterates to create detailed plans based on business needs
and existing business descriptions in the database.
"""
from openai import OpenAI
import os
import json
from typing import Dict, List, Optional
from shared.utils import load_env
from database import get_business, get_businesses_by_user

# Load environment variables
load_env()

# Initialize OpenAI client
api_key = os.getenv("OPENAI_API_KEY")
if not api_key:
    raise ValueError("OPENAI_API_KEY environment variable is not set")

openai_client = OpenAI(api_key=api_key)


def generate_video_plan(
    business_id: str,
    user_id: str,
    video_aims: Optional[str] = None,
    max_iterations: int = 3
) -> Dict:
    """
    Generate a video plan for a business using iterative LLM calls.
    
    This function:
    1. Fetches business information from the database
    2. Iteratively refines the plan based on business needs
    3. Creates an explicit plan with video requirements and editing instructions
    
    Args:
        business_id: UUID of the business
        user_id: UUID of the user
        video_aims: Optional specific aims for the video (if not provided, uses business aims)
        max_iterations: Maximum number of iterations to refine the plan
    
    Returns:
        Dict containing the complete video plan
    """
    # Get business information
    business = get_business(business_id, user_id)
    if not business:
        raise ValueError(f"Business {business_id} not found")
    
    # Get all businesses for context (to understand patterns)
    all_businesses = get_businesses_by_user(user_id, limit=10)
    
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
    
    # Iterative refinement
    for iteration in range(max_iterations - 1):
        refined_plan = _refine_plan(plan, business_context, all_businesses, iteration + 1)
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
    
    prompt = f"""You are a video production planner for small businesses and owner-operators. 
Create a detailed, explicit video plan that can be executed by a video editing system.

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
2. Specify exact editing operations (combine, audio modifications, transitions)
3. All videos will be MP4 format
4. Keep production quality moderate - suitable for small businesses
5. Make the plan executable by an automated video editing system
6. Include specific durations, transitions, and audio operations
7. The plan should be realistic and achievable with basic ffmpeg operations

Respond with ONLY valid JSON, no additional text."""

    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You are a video production planner. Always respond with valid JSON only."},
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


def _refine_plan(current_plan: Dict, business_context: Dict, all_businesses: List[Dict], iteration: int) -> Dict:
    """
    Refine the plan based on business needs and previous iterations.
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
                {"role": "system", "content": "You are a video production planner. Always respond with valid JSON only."},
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

