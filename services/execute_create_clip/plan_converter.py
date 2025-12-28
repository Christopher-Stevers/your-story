"""
Convert video plan JSON to natural language prompt for video-editing service.
"""
from typing import Dict, List


def convert_plan_to_prompt(plan_json: Dict) -> str:
    """
    Convert a video plan JSON structure to a natural language prompt
    that can be understood by the video-editing service's GPT-4 integration.
    
    Args:
        plan_json: The plan JSON structure from content-planning service
    
    Returns:
        str: Natural language prompt describing the video plan
    """
    overview = plan_json.get("overview", "Create a video")
    videos = plan_json.get("videos", [])
    
    prompt_parts = [f"Create a video based on this plan: {overview}"]
    
    if videos:
        prompt_parts.append("\n\nThe plan specifies the following videos:")
        
        for video in videos:
            video_id = video.get("video_id", "video")
            purpose = video.get("purpose", "")
            content_desc = video.get("content_description", "")
            target_duration = video.get("target_duration_seconds")
            
            video_desc = f"\n- {video_id}: {purpose}"
            if content_desc:
                video_desc += f" - {content_desc}"
            if target_duration:
                video_desc += f" (target duration: {target_duration} seconds)"
            prompt_parts.append(video_desc)
            
            # Add required clips
            required_clips = video.get("required_clips", [])
            if required_clips:
                prompt_parts.append(f"  Required clips for {video_id}:")
                for clip in required_clips:
                    clip_id = clip.get("clip_id", "clip")
                    clip_desc = clip.get("description", "")
                    duration = clip.get("duration_seconds")
                    objects = clip.get("required_objects", [])
                    actions = clip.get("required_actions", [])
                    scenes = clip.get("required_scenes", [])
                    
                    clip_info = f"    - {clip_id}: {clip_desc}"
                    if duration:
                        clip_info += f" ({duration}s)"
                    if objects:
                        clip_info += f" Objects: {', '.join(objects)}"
                    if actions:
                        clip_info += f" Actions: {', '.join(actions)}"
                    if scenes:
                        clip_info += f" Scenes: {', '.join(scenes)}"
                    prompt_parts.append(clip_info)
            
            # Add editing instructions
            editing = video.get("editing_instructions", {})
            if editing:
                prompt_parts.append(f"\n  Editing instructions for {video_id}:")
                
                # Combine videos
                combine_videos = editing.get("combine_videos", [])
                if combine_videos:
                    for combine_op in combine_videos:
                        input_clips = combine_op.get("input_clips", [])
                        order = combine_op.get("order", input_clips)
                        transitions = combine_op.get("transitions", [])
                        
                        if order:
                            prompt_parts.append(f"    - Combine clips in this order: {', '.join(order)}")
                        
                        if transitions:
                            for trans in transitions:
                                trans_from = trans.get("from", "")
                                trans_to = trans.get("to", "")
                                trans_type = trans.get("type", "cut")
                                trans_duration = trans.get("duration_seconds", 0)
                                
                                trans_desc = f"      Transition from {trans_from} to {trans_to}: {trans_type}"
                                if trans_duration > 0:
                                    trans_desc += f" ({trans_duration}s)"
                                prompt_parts.append(trans_desc)
                
                # Audio modifications
                audio_mods = editing.get("audio_modifications", [])
                if audio_mods:
                    for audio_mod in audio_mods:
                        clip_id = audio_mod.get("clip_id", "")
                        operation = audio_mod.get("operation", "")
                        params = audio_mod.get("parameters", {})
                        
                        mod_desc = f"    - Audio modification for {clip_id}: {operation}"
                        if params:
                            param_strs = []
                            if "volume_db" in params:
                                param_strs.append(f"volume: {params['volume_db']}dB")
                            if "fade_duration_seconds" in params:
                                param_strs.append(f"fade: {params['fade_duration_seconds']}s")
                            if param_strs:
                                mod_desc += f" ({', '.join(param_strs)})"
                        prompt_parts.append(mod_desc)
                
                # Audio splicing
                audio_splicing = editing.get("audio_splicing", [])
                if audio_splicing:
                    for splice in audio_splicing:
                        base_clip = splice.get("base_clip", "")
                        overlay_clips = splice.get("overlay_clips", [])
                        
                        if base_clip and overlay_clips:
                            prompt_parts.append(f"    - Audio splicing: overlay {len(overlay_clips)} clip(s) onto {base_clip}")
                            for overlay in overlay_clips:
                                overlay_id = overlay.get("clip_id", "")
                                start_time = overlay.get("start_time_seconds", 0)
                                duration = overlay.get("duration_seconds", 0)
                                volume = overlay.get("volume_db", 0)
                                
                                overlay_desc = f"      Overlay {overlay_id} at {start_time}s for {duration}s"
                                if volume != 0:
                                    overlay_desc += f" at {volume}dB"
                                prompt_parts.append(overlay_desc)
    
    # Add execution instructions
    prompt_parts.append("\n\nExecute this plan by:")
    prompt_parts.append("1. Finding or creating the required video clips")
    prompt_parts.append("2. Combining them according to the specified order and transitions")
    prompt_parts.append("3. Applying the specified audio modifications")
    prompt_parts.append("4. Outputting the final video file")
    
    return "\n".join(prompt_parts)


def extract_video_requirements(plan_json: Dict) -> Dict:
    """
    Extract key requirements from the plan for easier processing.
    
    Args:
        plan_json: The plan JSON structure
    
    Returns:
        Dict with extracted requirements
    """
    videos = plan_json.get("videos", [])
    all_clips = []
    all_editing_ops = []
    
    for video in videos:
        clips = video.get("required_clips", [])
        all_clips.extend(clips)
        
        editing = video.get("editing_instructions", {})
        if editing:
            all_editing_ops.append(editing)
    
    return {
        "target_duration": plan_json.get("target_duration_seconds"),
        "video_count": plan_json.get("video_count", len(videos)),
        "clips": all_clips,
        "editing_operations": all_editing_ops
    }

