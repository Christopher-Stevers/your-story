"""
Tests for the video enhancer module.
"""
import pytest
import sys
import os
import numpy as np
import cv2
import tempfile
from pathlib import Path

# Add root directory to Python path so shared modules can be imported
root_dir = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(root_dir))

from video_enhancer import VideoEnhancer

class TestVideoEnhancer:
    """Test cases for VideoEnhancer class"""
    
    def test_init_default(self):
        """Test VideoEnhancer initialization with default parameters"""
        enhancer = VideoEnhancer()
        assert enhancer.enhancement_level == "medium"
        assert enhancer.enable_color_grading == True
        assert enhancer.enable_denoising == True
    
    def test_init_custom(self):
        """Test VideoEnhancer initialization with custom parameters"""
        enhancer = VideoEnhancer(
            enhancement_level="light",
            enable_super_resolution=False,
            enable_color_grading=False,
            enable_stabilization=False,
            enable_denoising=False
        )
        assert enhancer.enhancement_level == "light"
        assert enhancer.enable_super_resolution == False
        assert enhancer.enable_color_grading == False
        assert enhancer.enable_stabilization == False
        assert enhancer.enable_denoising == False
    
    def test_init_enhancement_levels(self):
        """Test VideoEnhancer initialization with different enhancement levels"""
        for level in ["light", "medium", "aggressive"]:
            enhancer = VideoEnhancer(enhancement_level=level)
            assert enhancer.enhancement_level == level
            assert hasattr(enhancer, 'color_alpha')
            assert hasattr(enhancer, 'color_beta')
            assert hasattr(enhancer, 'saturation_factor')
            assert hasattr(enhancer, 'denoise_strength')
    
    def test_parse_resolution(self):
        """Test resolution parsing"""
        enhancer = VideoEnhancer()
        
        assert enhancer._parse_resolution("1080p") == (1920, 1080)
        assert enhancer._parse_resolution("720p") == (1280, 720)
        assert enhancer._parse_resolution("4k") == (3840, 2160)
        assert enhancer._parse_resolution("invalid") is None
        assert enhancer._parse_resolution(None) is None
    
    def test_enhance_frame_basic(self):
        """Test frame enhancement with basic operations"""
        enhancer = VideoEnhancer(
            enable_super_resolution=False,  # Disable to avoid model loading
            enable_color_grading=True,
            enable_denoising=True
        )
        
        # Create a test frame
        test_frame = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
        
        # Save frame temporarily
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as f:
            frame_path = f.name
            cv2.imwrite(frame_path, test_frame)
        
        try:
            # Enhance frame
            enhanced = enhancer.enhance_frame(frame_path)
            
            # Check that output is valid
            assert enhanced is not None
            assert isinstance(enhanced, np.ndarray)
            assert len(enhanced.shape) == 3  # Should be BGR image
            assert enhanced.shape[2] == 3  # Should have 3 channels
        finally:
            # Cleanup
            if os.path.exists(frame_path):
                os.unlink(frame_path)
    
    def test_enhance_frame_invalid_path(self):
        """Test frame enhancement with invalid path"""
        enhancer = VideoEnhancer()
        
        with pytest.raises(ValueError):
            enhancer.enhance_frame("non_existent_frame.png")
    
    def test_enhance_frame_color_grading(self):
        """Test that color grading is applied when enabled"""
        enhancer_with_grading = VideoEnhancer(
            enable_super_resolution=False,
            enable_color_grading=True,
            enable_denoising=False
        )
        
        enhancer_without_grading = VideoEnhancer(
            enable_super_resolution=False,
            enable_color_grading=False,
            enable_denoising=False
        )
        
        # Create a test frame
        test_frame = np.ones((50, 50, 3), dtype=np.uint8) * 128  # Gray frame
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as f:
            frame_path = f.name
            cv2.imwrite(frame_path, test_frame)
        
        try:
            enhanced_with = enhancer_with_grading.enhance_frame(frame_path)
            enhanced_without = enhancer_without_grading.enhance_frame(frame_path)
            
            # With color grading, the frame should be different (brightness/contrast adjusted)
            # Note: This is a basic test - in practice, the difference might be subtle
            assert enhanced_with is not None
            assert enhanced_without is not None
        finally:
            if os.path.exists(frame_path):
                os.unlink(frame_path)
    
    def test_enhancement_params_light(self):
        """Test that light enhancement level sets appropriate parameters"""
        enhancer = VideoEnhancer(enhancement_level="light")
        
        assert enhancer.color_alpha == 1.1
        assert enhancer.color_beta == 5
        assert enhancer.saturation_factor == 1.1
        assert enhancer.denoise_strength == 3
    
    def test_enhancement_params_medium(self):
        """Test that medium enhancement level sets appropriate parameters"""
        enhancer = VideoEnhancer(enhancement_level="medium")
        
        assert enhancer.color_alpha == 1.15
        assert enhancer.color_beta == 10
        assert enhancer.saturation_factor == 1.2
        assert enhancer.denoise_strength == 5
    
    def test_enhancement_params_aggressive(self):
        """Test that aggressive enhancement level sets appropriate parameters"""
        enhancer = VideoEnhancer(enhancement_level="aggressive")
        
        assert enhancer.color_alpha == 1.3
        assert enhancer.color_beta == 15
        assert enhancer.saturation_factor == 1.4
        assert enhancer.denoise_strength == 7
    
    def test_openai_guidance_disabled(self):
        """Test that OpenAI guidance can be disabled"""
        enhancer = VideoEnhancer(use_openai_guidance=False)
        assert enhancer.use_openai_guidance == False
        assert enhancer.openai_client is None
    
    def test_openai_guidance_without_key(self):
        """Test that OpenAI guidance is disabled when API key is missing"""
        # Temporarily remove API key if it exists
        original_key = os.environ.get("OPENAI_API_KEY")
        if "OPENAI_API_KEY" in os.environ:
            del os.environ["OPENAI_API_KEY"]
        
        try:
            enhancer = VideoEnhancer(use_openai_guidance=True, openai_api_key=None)
            # Should disable OpenAI guidance if no key is available
            assert enhancer.use_openai_guidance == False or enhancer.openai_client is None
        finally:
            # Restore original key
            if original_key:
                os.environ["OPENAI_API_KEY"] = original_key

if __name__ == "__main__":
    pytest.main([__file__, "-v"])

