import openai
import re
import json
from typing import Dict, List, Optional, Tuple
import os
from token_monitor import token_monitor

# OpenAI API key will be loaded in the class initialization

class AIRecipeExtractor:
    def __init__(self):
        # Initialize OpenAI client with proper configuration
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            raise ValueError("OPENAI_API_KEY environment variable is required")
        
        print(f"DEBUG: Initializing OpenAI client with API key: {api_key[:10]}...")
        print(f"DEBUG: OpenAI version: {openai.__version__}")
        
        try:
            self.client = openai.OpenAI(
                api_key=api_key,
                timeout=30.0  # Add timeout to prevent hanging
            )
            print("DEBUG: OpenAI client initialized successfully")
        except Exception as e:
            print(f"DEBUG: OpenAI client initialization failed: {e}")
            print(f"DEBUG: Error type: {type(e)}")
            print(f"DEBUG: Error args: {e.args}")
            raise
    
    def extract_from_text(self, text: str, source_type: str = "instagram") -> Dict:
        """
        Extract recipe from text using AI with exact text preservation
        Includes token usage monitoring and limits
        """
        try:
            # Estimate token usage
            estimated_tokens = token_monitor.estimate_tokens(text) + 1000  # Add buffer for prompt
            
            # Check limits before making request
            allowed, reason = token_monitor.check_limits(estimated_tokens)
            if not allowed:
                return {
                    'title': 'Recipe Extraction Blocked',
                    'ingredients': '',
                    'instructions': f'Request blocked: {reason}. Please try again later or contact admin.',
                    'missing_info': 'Token limit exceeded',
                    'confidence': 0.0,
                    'source_text_used': 'None - blocked by limits',
                    'ai_processed': False,
                    'original_text': text,
                    'error': f'Token limit exceeded: {reason}'
                }
            
            prompt = self._build_extraction_prompt(text, source_type)
            
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",  # 200x cheaper than GPT-4, excellent for recipe extraction
                messages=[
                    {"role": "system", "content": "You are a recipe extraction expert. Always preserve exact text from source. Always return valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,  # Low temperature for consistency
                response_format={"type": "json_object"}  # Force JSON output
            )
            
            # Record actual token usage
            actual_tokens = response.usage.total_tokens if response.usage else estimated_tokens
            token_monitor.record_usage(actual_tokens)
            
            result = response.choices[0].message.content
            return self._parse_ai_response(result, text)
            
        except Exception as e:
            print(f"AI extraction error: {e}")
            return self._fallback_extraction(text)
    
    def analyze_video_content(self, video_description: str, image_urls: List[str] = None) -> Dict:
        """
        Analyze video content for recipe information when text is insufficient
        Includes token usage monitoring
        """
        try:
            # Estimate token usage
            estimated_tokens = token_monitor.estimate_tokens(video_description) + 800  # Add buffer for prompt
            
            # Check limits before making request
            allowed, reason = token_monitor.check_limits(estimated_tokens)
            if not allowed:
                return {
                    'title': 'Video Analysis Blocked',
                    'ingredients': '',
                    'instructions': f'Video analysis blocked: {reason}',
                    'confidence': 0.0,
                    'reasoning': f'Token limit exceeded: {reason}',
                    'ai_processed': False,
                    'source': 'video_analysis_blocked'
                }
            
            # For now, we'll use text analysis. In the future, we can add image analysis
            prompt = f"""
            Analyze this video description and determine what recipe is being made.
            Provide ingredients and instructions based on common cooking knowledge.
            
            Video description: {video_description}
            
            Return JSON with:
            - title: Recipe name
            - ingredients: List with quantities
            - instructions: Step-by-step instructions
            - confidence: Your confidence level (0-1)
            - reasoning: Why you made these assumptions
            """
            
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",  # 200x cheaper than GPT-4, excellent for recipe extraction
                messages=[
                    {"role": "system", "content": "You are a cooking expert. Analyze video content to determine recipes. Always return valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.2,
                response_format={"type": "json_object"}
            )
            
            # Record actual token usage
            actual_tokens = response.usage.total_tokens if response.usage else estimated_tokens
            token_monitor.record_usage(actual_tokens)
            
            result = response.choices[0].message.content
            return self._parse_video_analysis(result)
            
        except Exception as e:
            print(f"Video analysis error: {e}")
            return {"error": str(e)}
    
    def _build_extraction_prompt(self, text: str, source_type: str) -> str:
        """Build the AI prompt for recipe extraction"""
        
        base_prompt = f"""
        Extract recipe information from this {source_type} content. 
        
        CRITICAL RULES:
        1. PRESERVE EXACT TEXT from the source - do not rephrase or modify
        2. If text is unclear, mark as [UNCLEAR] but don't guess
        3. Maintain original formatting and quantities
        4. If information is missing, indicate what's missing
        5. FORMAT INSTRUCTIONS: Separate each step with a blank line (use \\n\\n between steps) for readability
        6. Keep ingredient list items separated by single newlines (\\n)
        
        Source text:
        {text}
        
        Return JSON with these fields:
        - title: Recipe name (or [NOT_FOUND] if not clear)
        - ingredients: Exact ingredient list as written, one per line (separated by \\n)
        - instructions: Exact instructions as written, with each step separated by blank line (\\n\\n between steps for readability)
        - missing_info: What information is missing (ingredients, instructions, quantities, etc.)
        - confidence: Your confidence in the extraction (0-1)
        - source_text_used: Which parts of the source text you used
        """
        
        return base_prompt
    
    def _parse_ai_response(self, ai_response: str, original_text: str) -> Dict:
        """Parse AI response and ensure exact text preservation"""
        try:
            # Try to extract JSON from response
            json_match = re.search(r'\{.*\}', ai_response, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                
                # Validate and clean the result
                return {
                    'title': result.get('title', 'Untitled Recipe'),
                    'ingredients': result.get('ingredients', ''),
                    'instructions': result.get('instructions', ''),
                    'missing_info': result.get('missing_info', ''),
                    'confidence': float(result.get('confidence', 0.5)),
                    'source_text_used': result.get('source_text_used', ''),
                    'ai_processed': True,
                    'original_text': original_text
                }
            else:
                return self._fallback_extraction(original_text)
                
        except json.JSONDecodeError:
            return self._fallback_extraction(original_text)
    
    def _parse_video_analysis(self, ai_response: str) -> Dict:
        """Parse video analysis response"""
        try:
            json_match = re.search(r'\{.*\}', ai_response, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                return {
                    'title': result.get('title', 'Video Recipe'),
                    'ingredients': result.get('ingredients', ''),
                    'instructions': result.get('instructions', ''),
                    'confidence': float(result.get('confidence', 0.3)),
                    'reasoning': result.get('reasoning', ''),
                    'ai_processed': True,
                    'source': 'video_analysis'
                }
            else:
                return {"error": "Could not parse video analysis"}
                
        except json.JSONDecodeError:
            return {"error": "Invalid JSON in video analysis"}
    
    def _fallback_extraction(self, text: str) -> Dict:
        """Fallback extraction when AI fails"""
        return {
            'title': 'Recipe from Text',
            'ingredients': '',
            'instructions': 'Please review and add recipe details manually',
            'missing_info': 'All recipe information',
            'confidence': 0.1,
            'source_text_used': 'None - AI extraction failed',
            'ai_processed': False,
            'original_text': text
        }
    
    def extract_from_instagram_hierarchy(self, caption: str, pinned_comments: List[str] = None, video_description: str = None, source_url: str = None) -> Dict:
        """
        Implement the EXACT Instagram extraction hierarchy as specified:
        
        1) See if caption provides recipe and instructions. If so, return exact recipe and instructions as given in caption.
           If only recipe OR only instructions, must secondarily check comment section (pinned comments by author) for missing information.
           If missing info cannot be found, must interpret/estimate missing information based on video and public knowledge.
        
        2) If caption provides neither recipe nor instructions, check comment section (pinned comments by author)
        
        3) If recipe and instructions not present in caption or pinned comments, interpret video and determine ingredients,
           quantities/ratios for typical amount, and instructions based on public knowledge.
        
        Edge cases:
        - Ingredients provided but quantities not: interpret quantities/ratios from public knowledge
        - Instructions present but full ingredient list not: interpret missing ingredients from instructions + video + public knowledge
        """
        
        try:
            print(f"🔍 INSTAGRAM HIERARCHY: caption_length={len(caption)}, comments={len(pinned_comments) if pinned_comments else 0}")
            
            # Step 1: Analyze caption completeness
            caption_analysis = self._analyze_instagram_caption(caption)
            print(f"🔍 CAPTION ANALYSIS: {caption_analysis}")
            
            # Case 1: Caption has both recipe AND instructions
            if caption_analysis['has_recipe'] and caption_analysis['has_instructions']:
                print("🔍 CASE 1: Caption has both recipe AND instructions - using caption only")
                result = self._extract_exact_from_caption(caption)
                result['source_text_used'] = 'caption_only'
                result['missing_info'] = 'None'
                result['extraction_method'] = 'exact_caption_text'
                return result
            
            # Case 2: Caption has recipe OR instructions (but not both)
            elif caption_analysis['has_recipe'] or caption_analysis['has_instructions']:
                print("🔍 CASE 2: Caption has recipe OR instructions (but not both) - checking comments then video")
                return self._handle_partial_caption(caption, caption_analysis, pinned_comments, video_description, source_url)
            
            # Case 3: Caption has neither recipe nor instructions
            else:
                print("🔍 CASE 3: Caption has neither recipe nor instructions - checking comments then video")
                return self._handle_empty_caption(caption, pinned_comments, video_description, source_url)
                
        except Exception as e:
            print(f"Instagram hierarchy extraction error: {e}")
            return self._fallback_extraction(caption)
    
    def _analyze_instagram_caption(self, caption: str) -> Dict:
        """Analyze Instagram caption to determine what recipe information it contains"""
        prompt = f"""
        Analyze this Instagram caption to determine exactly what recipe information it contains.
        
        Caption: "{caption}"
        
        Return JSON with:
        - has_recipe: true if ingredients are listed (even without quantities)
        - has_instructions: true if cooking steps/procedures are provided
        - has_quantities: true if ingredient quantities/amounts are specified
        - has_complete_recipe: true if both ingredients AND instructions are present
        - recipe_confidence: 0-1 confidence that ingredients are present
        - instructions_confidence: 0-1 confidence that instructions are present
        - missing_quantities: true if ingredients lack specific amounts
        - analysis_notes: brief explanation of what was found
        """
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",  # 200x cheaper than GPT-4, excellent for recipe extraction
                messages=[
                    {"role": "system", "content": "You are an expert at analyzing recipe content in Instagram captions. Be precise about what information is present. Always return valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                response_format={"type": "json_object"}
            )
            
            result = response.choices[0].message.content
            return json.loads(result)
            
        except Exception as e:
            print(f"Caption analysis error: {e}")
            return {
                "has_recipe": False, 
                "has_instructions": False, 
                "has_quantities": False,
                "has_complete_recipe": False,
                "recipe_confidence": 0, 
                "instructions_confidence": 0,
                "missing_quantities": False,
                "analysis_notes": "Analysis failed"
            }
    
    def _extract_exact_from_caption(self, caption: str) -> Dict:
        """Extract recipe EXACTLY as given in caption (no modifications)"""
        prompt = f"""
        Extract the recipe EXACTLY as provided in this Instagram caption. Do not modify, simplify, or change any text.
        
        Caption: "{caption}"
        
        Return JSON with:
        - title: Recipe name (exact as given)
        - ingredients: EXACT ingredient list with quantities as provided (one per line, separated by \\n)
        - instructions: EXACT step-by-step instructions as provided (each step separated by \\n\\n for easy reading)
        - confidence: 1.0 (since caption contains complete recipe)
        - extraction_method: "exact_caption_text"
        - original_text: The caption text used
        """
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",  # 200x cheaper than GPT-4, excellent for recipe extraction
                messages=[
                    {"role": "system", "content": "You are a recipe extraction expert. Extract EXACT text without any modifications, simplifications, or changes. Always return valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                response_format={"type": "json_object"}
            )
            
            result = response.choices[0].message.content
            parsed = self._parse_ai_response(result, caption)
            parsed['extraction_method'] = 'exact_caption_text'
            parsed['original_text'] = caption
            return parsed
            
        except Exception as e:
            print(f"Exact caption extraction error: {e}")
            return self._fallback_extraction(caption)
    
    def _handle_partial_caption(self, caption: str, analysis: Dict, pinned_comments: List[str], video_description: str, source_url: str = None) -> Dict:
        """Handle case where caption has recipe OR instructions (but not both)"""
        
        print(f"🔍 PARTIAL CAPTION: has_recipe={analysis['has_recipe']}, has_instructions={analysis['has_instructions']}")
        
        # Step 1: Extract what's available from caption
        caption_result = self.extract_from_text(caption, "instagram_partial")
        caption_result['source_text_used'] = 'caption_partial'
        
        # Determine what's missing
        missing_recipe = not analysis['has_recipe']
        missing_instructions = not analysis['has_instructions']
        missing_quantities = analysis['missing_quantities']
        
        print(f"🔍 MISSING: recipe={missing_recipe}, instructions={missing_instructions}")
        
        # Step 2: Check pinned comments for missing information
        if pinned_comments and (missing_recipe or missing_instructions):
            print(f"🔍 CHECKING PINNED COMMENTS: {len(pinned_comments)} comments")
            comments_result = self._extract_from_pinned_comments(pinned_comments, missing_recipe, missing_instructions)
            
            # Merge caption with comments
            merged = self._merge_caption_with_comments(caption_result, comments_result, missing_recipe, missing_instructions)
            
            # If still missing info, use video analysis
            if merged['missing_info'] != 'None':
                print(f"🔍 STILL MISSING AFTER COMMENTS: {merged['missing_info']} - TRIGGERING VIDEO ANALYSIS")
                return self._complete_with_video_analysis(merged, video_description, caption, source_url)
            
            return merged
        
        # Step 3: If no comments, use video analysis for missing parts
        print(f"🔍 NO COMMENTS - TRIGGERING VIDEO ANALYSIS for missing: recipe={missing_recipe}, instructions={missing_instructions}")
        return self._complete_with_video_analysis(caption_result, video_description, caption, source_url)
    
    def _handle_empty_caption(self, caption: str, pinned_comments: List[str], video_description: str, source_url: str = None) -> Dict:
        """Handle case where caption has neither recipe nor instructions"""
        
        print(f"🔍 EMPTY CAPTION: caption_length={len(caption)}, comments={len(pinned_comments) if pinned_comments else 0}")
        
        # Step 1: Check pinned comments first
        if pinned_comments:
            print(f"🔍 CHECKING PINNED COMMENTS: {len(pinned_comments)} comments")
            comments_result = self._extract_from_pinned_comments(pinned_comments, missing_recipe=True, missing_instructions=True)
            comments_result['source_text_used'] = 'pinned_comments_only'
            
            # If comments provide complete recipe, return it
            if comments_result['missing_info'] == 'None':
                print("🔍 COMMENTS PROVIDED COMPLETE RECIPE")
                return comments_result
        
            # If comments are incomplete, use video analysis
            print(f"🔍 COMMENTS INCOMPLETE: {comments_result['missing_info']} - TRIGGERING VIDEO ANALYSIS")
            return self._extract_from_video_with_public_knowledge(caption, video_description, source_url)
        
        # Step 2: No caption or comments with recipe info - use video analysis
        print("🔍 NO CAPTION OR COMMENTS - TRIGGERING VIDEO ANALYSIS")
        return self._extract_from_video_with_public_knowledge(caption, video_description, source_url)
    
    def _extract_from_pinned_comments(self, pinned_comments: List[str], missing_recipe: bool, missing_instructions: bool) -> Dict:
        """Extract recipe from pinned comments, focusing on missing information"""
        
        focus_text = ""
        if missing_recipe and missing_instructions:
            focus_text = "Look for both ingredients and cooking instructions in the pinned comments."
        elif missing_recipe:
            focus_text = "Look for ingredient list in the pinned comments."
        elif missing_instructions:
            focus_text = "Look for cooking instructions in the pinned comments."
        
        comments_text = '\n\n'.join(pinned_comments)
        
        prompt = f"""
        Extract recipe information from these Instagram pinned comments.
        
        {focus_text}
        
        IMPORTANT: Return the EXACT text as provided in the comments. Do not modify or simplify.
        
        Pinned Comments:
        {comments_text}
        
        Return JSON with:
        - title: Recipe name (from comments or infer if not provided)
        - ingredients: EXACT ingredient list as provided (one per line, separated by \\n)
        - instructions: EXACT instructions as provided (each step separated by \\n\\n for readability)
        - confidence: Your confidence level (0-1)
        - source_text_used: "pinned_comments"
        - missing_info: What information is still missing
        """
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",  # 200x cheaper than GPT-4, excellent for recipe extraction
                messages=[
                    {"role": "system", "content": "You are a recipe extraction expert. Extract EXACT text from comments without modifications. Always return valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1
            )
            
            result = response.choices[0].message.content
            parsed = self._parse_ai_response(result, comments_text)
            parsed['source_text_used'] = 'pinned_comments'
            return parsed
            
        except Exception as e:
            print(f"Pinned comments extraction error: {e}")
            return self._fallback_extraction(comments_text)
    
    def _merge_caption_with_comments(self, caption_result: Dict, comments_result: Dict, missing_recipe: bool, missing_instructions: bool) -> Dict:
        """Merge caption and comments results intelligently"""
        merged = caption_result.copy()
        
        # Fill in missing ingredients from comments
        if missing_recipe and comments_result.get('ingredients'):
            merged['ingredients'] = str(comments_result['ingredients'])
        
        # Fill in missing instructions from comments
        if missing_instructions and comments_result.get('instructions'):
            merged['instructions'] = str(comments_result['instructions'])
        
        # Update confidence
        merged['confidence'] = max(merged.get('confidence', 0), comments_result.get('confidence', 0))
        
        # Update source text used
        merged['source_text_used'] = 'caption + pinned_comments'
        
        # Update missing info
        missing = []
        if not merged.get('ingredients'):
            missing.append('ingredients')
        if not merged.get('instructions'):
            missing.append('instructions')
        merged['missing_info'] = ', '.join(missing) if missing else 'None'
        
        # Ensure ingredients and instructions are always strings
        merged['ingredients'] = str(merged.get('ingredients', ''))
        merged['instructions'] = str(merged.get('instructions', ''))
        
        return merged
    
    def _mark_incomplete_extraction(self, partial_result: Dict, caption: str) -> Dict:
        """Mark incomplete extraction with clear messaging instead of AI hallucination"""
        result = partial_result.copy()
        
        # Determine what's missing
        missing_items = []
        if not result.get('ingredients') or result.get('ingredients') == '':
            result['ingredients'] = '[MISSING - Not found in caption or comments]'
            missing_items.append('ingredients')
        
        if not result.get('instructions') or result.get('instructions') == '':
            result['instructions'] = '[MISSING - Not found in caption or comments]'
            missing_items.append('instructions')
        
        # Build clear notes
        missing_text = ' and '.join(missing_items)
        result['notes'] = f'⚠️ {missing_text.capitalize()} not found in caption or pinned comments. Video analysis will be available in a future update. You can manually add the missing information.'
        
        result['missing_info'] = ', '.join(missing_items)
        result['extraction_method'] = 'incomplete'
        result['ai_processed'] = True
        
        return result
    
    def _extract_instagram_url_from_context(self, partial_result: Dict, video_description: str, caption: str) -> Optional[str]:
        """Extract Instagram URL from various context sources"""
        import re
        
        # Check if URL is in the partial result
        if 'source_url' in partial_result:
            url = partial_result['source_url']
            if 'instagram.com/reel/' in url:
                return url
        
        # Check video description
        if video_description:
            instagram_match = re.search(r'https://www\.instagram\.com/reel/[A-Za-z0-9_-]+/?', video_description)
            if instagram_match:
                return instagram_match.group(0)
        
        # Check caption
        if caption:
            instagram_match = re.search(r'https://www\.instagram\.com/reel/[A-Za-z0-9_-]+/?', caption)
            if instagram_match:
                return instagram_match.group(0)
        
        return None
    
    
    def _complete_with_video_analysis(self, partial_result: Dict, video_description: str, caption: str, source_url: str = None) -> Dict:
        """
        Complete missing recipe information using multimodal video analysis
        
        This analyzes the actual video content (audio + visual) to fill in missing recipe information.
        """
        try:
            print("🎬 STARTING MULTIMODAL VIDEO ANALYSIS (partial completion)")
            from multimodal_video_analyzer import multimodal_analyzer
            
            # Get the Instagram URL from the source_url parameter or context
            instagram_url = source_url or self._extract_instagram_url_from_context(partial_result, video_description, caption)
            
            if not instagram_url:
                print("❌ No Instagram URL found for video analysis")
                return self._mark_incomplete_extraction(partial_result, caption)
            
            print(f"🎬 Video analysis URL: {instagram_url}")
            
            # Analyze the video with multimodal approach
            video_result = multimodal_analyzer.analyze_video_for_recipe(instagram_url)
            
            if not video_result.get('success'):
                print(f"❌ Video analysis failed: {video_result.get('error')}")
                return self._mark_incomplete_extraction(partial_result, caption)
            
            # Extract multimodal content
            audio_transcript = video_result.get('audio_transcript', '')
            visual_analysis = video_result.get('visual_analysis', '')
            frame_count = video_result.get('frame_count', 0)
            
            if not audio_transcript.strip() and not visual_analysis.strip():
                print("❌ No content found in video analysis")
                return self._mark_incomplete_extraction(partial_result, caption)
            
            print(f"✅ Video analysis found: {len(audio_transcript)} chars audio, {len(visual_analysis)} chars visual, {frame_count} frames")
            
            # Use AI to analyze the multimodal content and complete the recipe
            return self._analyze_multimodal_content_for_recipe(partial_result, audio_transcript, visual_analysis, caption)
            
        except Exception as e:
            print(f"❌ Error in multimodal video analysis: {e}")
            return self._mark_incomplete_extraction(partial_result, caption)
    
    def _analyze_multimodal_content_for_recipe(self, partial_result: Dict, audio_transcript: str, visual_analysis: str, caption: str) -> Dict:
        """
        Analyze multimodal content (audio + visual) to complete missing recipe information
        """
        try:
            print("🧠 Analyzing multimodal content to complete recipe...")
            
            # Combine all available information
            combined_content = f"""
            CAPTION: {caption}
            
            AUDIO TRANSCRIPT: {audio_transcript}
            
            VISUAL ANALYSIS: {visual_analysis}
            """
            
            # Determine what's missing from partial result
            missing_ingredients = 'ingredients' in partial_result.get('missing_info', '')
            missing_instructions = 'instructions' in partial_result.get('missing_info', '')
            missing_quantities = 'quantities' in partial_result.get('missing_info', '')
            
            # Create targeted prompt based on what's missing
            if missing_ingredients and missing_instructions:
                task = "extract both ingredients and instructions"
            elif missing_ingredients:
                task = "extract missing ingredients"
            elif missing_instructions:
                task = "extract missing instructions"
            elif missing_quantities:
                task = "extract missing quantities"
            else:
                task = "extract any missing recipe information"
        
            prompt = f"""
            You are analyzing multimodal content (audio transcript + visual analysis) from an Instagram cooking video to {task}.
        
            CURRENT PARTIAL RECIPE:
        Title: {partial_result.get('title', 'Unknown')}
            Ingredients: {partial_result.get('ingredients', '')}
            Instructions: {partial_result.get('instructions', '')}
            
            MULTIMODAL CONTENT:
            {combined_content}
            
            INSTRUCTIONS:
            1. Listen to the audio transcript for spoken ingredients, quantities, and cooking instructions
            2. Look at the visual analysis for ingredients shown, cooking techniques, and measurements
            3. Extract the missing information to complete the recipe
            4. Be specific about quantities and measurements when mentioned
            5. Format ingredients as a clean list, one per line
            6. Format instructions as numbered steps with clear, detailed descriptions
            7. Use exact text from audio when possible, but interpret visual cues intelligently
            
            Return ONLY a JSON object with the missing information:
            {{
                "ingredients": "list of missing ingredients (if any)",
                "instructions": "missing instructions (if any)",
                "quantities": "missing quantities/measurements (if any)",
                "confidence": 0.0-1.0,
                "notes": "any additional observations"
            }}
            
            Always return valid JSON.
            """
            
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                max_tokens=2000
            )
            
            result = json.loads(response.choices[0].message.content)
            
            # Merge with partial result
            completed_result = partial_result.copy()
            
            if result.get('ingredients'):
                current_ingredients = completed_result.get('ingredients', '')
                if current_ingredients and not current_ingredients.endswith('\n'):
                    current_ingredients += '\n'
                completed_result['ingredients'] = current_ingredients + result['ingredients']
            
            if result.get('instructions'):
                current_instructions = completed_result.get('instructions', '')
                if current_instructions and not current_instructions.endswith('\n'):
                    current_instructions += '\n'
                completed_result['instructions'] = current_instructions + result['instructions']
            
            # Update metadata
            completed_result['source_text_used'] = 'multimodal_video_analysis'
            completed_result['extraction_method'] = 'multimodal_completion'
            completed_result['confidence'] = result.get('confidence', 0.8)
            completed_result['missing_info'] = 'None'
            completed_result['notes'] = f"✅ Completed using multimodal video analysis: {result.get('notes', '')}"
            completed_result['ai_processed'] = True
            
            print(f"✅ Multimodal analysis completed with confidence: {result.get('confidence', 0.8)}")
            return completed_result
            
        except Exception as e:
            print(f"❌ Error in multimodal content analysis: {e}")
            return self._mark_incomplete_extraction(partial_result, caption)
    
    def _analyze_multimodal_content_for_complete_recipe(self, audio_transcript: str, visual_analysis: str, caption: str) -> Dict:
        """
        Analyze multimodal content (audio + visual) to create complete recipe from scratch
        """
        try:
            print("🧠 Analyzing multimodal content to create complete recipe...")
            
            # Combine all available information
            combined_content = f"""
            CAPTION: {caption}
            
            AUDIO TRANSCRIPT: {audio_transcript}
            
            VISUAL ANALYSIS: {visual_analysis}
            """
        
            prompt = f"""
            You are analyzing multimodal content (audio transcript + visual analysis) from an Instagram cooking video to extract a complete recipe.
            
            MULTIMODAL CONTENT:
            {combined_content}
            
            INSTRUCTIONS:
            1. Listen to the audio transcript for spoken ingredients, quantities, and cooking instructions
            2. Look at the visual analysis for ingredients shown, cooking techniques, and measurements
            3. Extract a complete recipe with ingredients, quantities, and step-by-step instructions
            4. Be specific about quantities and measurements when mentioned
            5. Format ingredients as a clean list, one per line
            6. Format instructions as numbered steps with clear, detailed descriptions
            7. Use exact text from audio when possible, but interpret visual cues intelligently
            8. If information is unclear, make reasonable estimates based on cooking knowledge
            
            Return ONLY a JSON object:
            {{
                "title": "Recipe title based on content",
                "ingredients": "complete ingredient list with quantities",
                "instructions": "step-by-step cooking instructions",
                "confidence": 0.0-1.0,
                "notes": "any observations about the recipe"
            }}
            
            Always return valid JSON.
            """
            
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                max_tokens=2000
            )
            
            result = json.loads(response.choices[0].message.content)
            
            # Add metadata
            result['source_text_used'] = 'multimodal_video_analysis'
            result['extraction_method'] = 'multimodal_complete'
            result['missing_info'] = 'None'
            result['ai_processed'] = True
            
            print(f"✅ Complete recipe extracted with confidence: {result.get('confidence', 0.8)}")
            return result
            
        except Exception as e:
            print(f"❌ Error in complete multimodal analysis: {e}")
            return {
                'title': 'Instagram Recipe (Incomplete)',
                'ingredients': '[MISSING - Multimodal analysis error]',
                'instructions': '[MISSING - Multimodal analysis error]',
                'missing_info': 'ingredients, instructions',
                'confidence': 0.0,
                'source_text_used': 'none',
                'extraction_method': 'incomplete',
                'notes': f'⚠️ Multimodal analysis error: {str(e)}. You can manually add the recipe details.',
                'ai_processed': True
            }
    
    def _extract_from_video_with_public_knowledge(self, caption: str, video_description: str, source_url: str = None) -> Dict:
        """
        Extract complete recipe from video using multimodal video analysis + public knowledge
        
        This analyzes the actual video content (audio + visual) when caption and comments have no recipe info.
        """
        try:
            from multimodal_video_analyzer import multimodal_analyzer
            
            # Get the Instagram URL from the source_url parameter or context
            instagram_url = source_url or self._extract_instagram_url_from_context({}, video_description, caption)
            
            if not instagram_url:
                print("No Instagram URL found for video analysis")
                return {
                    'title': 'Instagram Recipe (Incomplete)',
                    'ingredients': '[MISSING - Not found in caption or comments]',
                    'instructions': '[MISSING - Not found in caption or comments]',
                    'missing_info': 'ingredients, instructions',
                    'confidence': 0.0,
                    'source_text_used': 'none',
                    'extraction_method': 'incomplete',
                    'notes': '⚠️ Ingredients and instructions not found in caption or pinned comments. Video analysis will be available in a future update. You can manually add the recipe details.',
                    'ai_processed': True
                }
            
            print(f"Starting complete multimodal video analysis for: {instagram_url}")
            print(f"🔍 DEBUG: About to import multimodal_analyzer...")
            
            # Analyze the video with multimodal approach
            print(f"🔍 DEBUG: Calling multimodal_analyzer.analyze_video_for_recipe...")
            video_result = multimodal_analyzer.analyze_video_for_recipe(instagram_url)
            print(f"🔍 DEBUG: multimodal_analyzer returned: {video_result}")
            
            if not video_result.get('success'):
                print(f"Video analysis failed: {video_result.get('error')}")
                return {
                    'title': 'Instagram Recipe (Incomplete)',
                    'ingredients': '[MISSING - Video analysis failed]',
                    'instructions': '[MISSING - Video analysis failed]',
                    'missing_info': 'ingredients, instructions',
                    'confidence': 0.0,
                    'source_text_used': 'none',
                    'extraction_method': 'incomplete',
                    'notes': f'⚠️ Video analysis failed: {video_result.get("error")}. You can manually add the recipe details.',
                    'ai_processed': True
                }
            
            # Extract multimodal content
            audio_transcript = video_result.get('audio_transcript', '')
            visual_analysis = video_result.get('visual_analysis', '')
            frame_count = video_result.get('frame_count', 0)
            
            if not audio_transcript.strip() and not visual_analysis.strip():
                print("No content found in video analysis")
                return {
                    'title': 'Instagram Recipe (Incomplete)',
                    'ingredients': '[MISSING - No content found in video]',
                    'instructions': '[MISSING - No content found in video]',
                    'missing_info': 'ingredients, instructions',
                    'confidence': 0.0,
                    'source_text_used': 'none',
                    'extraction_method': 'incomplete',
                    'notes': '⚠️ No content found in video analysis. You can manually add the recipe details.',
                    'ai_processed': True
                }
            
            print(f"Video analysis found: {len(audio_transcript)} chars audio, {len(visual_analysis)} chars visual, {frame_count} frames")
            
            # Use AI to extract complete recipe from multimodal content
            return self._analyze_multimodal_content_for_complete_recipe(audio_transcript, visual_analysis, caption)
            
        except Exception as e:
            print(f"Error in complete video analysis: {e}")
            return {
                'title': 'Instagram Recipe (Incomplete)',
                'ingredients': '[MISSING - Video analysis error]',
                'instructions': '[MISSING - Video analysis error]',
                'missing_info': 'ingredients, instructions',
                'confidence': 0.0,
                'source_text_used': 'none',
                'extraction_method': 'incomplete',
                'notes': f'⚠️ Video analysis error: {str(e)}. You can manually add the recipe details.',
                'ai_processed': True
            }
    
    
    def _merge_results(self, primary: Dict, secondary: Dict) -> Dict:
        """Merge two extraction results intelligently (legacy method for compatibility)"""
        merged = primary.copy()
        
        # Fill in missing ingredients
        if not merged['ingredients'] and secondary['ingredients']:
            merged['ingredients'] = str(secondary['ingredients'])
        
        # Fill in missing instructions
        if not merged['instructions'] and secondary['instructions']:
            merged['instructions'] = str(secondary['instructions'])
        
        # Update confidence
        merged['confidence'] = max(merged['confidence'], secondary['confidence'])
        
        # Update missing info
        missing = []
        if not merged['ingredients']:
            missing.append('ingredients')
        if not merged['instructions']:
            missing.append('instructions')
        merged['missing_info'] = ', '.join(missing) if missing else 'None'
        
        return merged

