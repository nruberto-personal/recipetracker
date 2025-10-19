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
    
    def extract_from_instagram_hierarchy(self, caption: str, pinned_comments: List[str] = None, video_description: str = None) -> Dict:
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
            # Step 1: Analyze caption completeness
            caption_analysis = self._analyze_instagram_caption(caption)
            
            # Case 1: Caption has both recipe AND instructions
            if caption_analysis['has_recipe'] and caption_analysis['has_instructions']:
                result = self._extract_exact_from_caption(caption)
                result['source_text_used'] = 'caption_only'
                result['missing_info'] = 'None'
                result['extraction_method'] = 'exact_caption_text'
                return result
            
            # Case 2: Caption has recipe OR instructions (but not both)
            elif caption_analysis['has_recipe'] or caption_analysis['has_instructions']:
                return self._handle_partial_caption(caption, caption_analysis, pinned_comments, video_description)
            
            # Case 3: Caption has neither recipe nor instructions
            else:
                return self._handle_empty_caption(caption, pinned_comments, video_description)
                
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
    
    def _handle_partial_caption(self, caption: str, analysis: Dict, pinned_comments: List[str], video_description: str) -> Dict:
        """Handle case where caption has recipe OR instructions (but not both)"""
        
        # Step 1: Extract what's available from caption
        caption_result = self.extract_from_text(caption, "instagram_partial")
        caption_result['source_text_used'] = 'caption_partial'
        
        # Determine what's missing
        missing_recipe = not analysis['has_recipe']
        missing_instructions = not analysis['has_instructions']
        missing_quantities = analysis['missing_quantities']
        
        # Step 2: Check pinned comments for missing information
        if pinned_comments and (missing_recipe or missing_instructions):
            comments_result = self._extract_from_pinned_comments(pinned_comments, missing_recipe, missing_instructions)
            
            # Merge caption with comments
            merged = self._merge_caption_with_comments(caption_result, comments_result, missing_recipe, missing_instructions)
            
            # If still missing info, use video + public knowledge
            if merged['missing_info'] != 'None':
                return self._complete_with_video_analysis(merged, video_description, caption)
            
            return merged
        
        # Step 3: If no comments, use video + public knowledge for missing parts
        return self._complete_with_video_analysis(caption_result, video_description, caption)
    
    def _handle_empty_caption(self, caption: str, pinned_comments: List[str], video_description: str) -> Dict:
        """Handle case where caption has neither recipe nor instructions"""
        
        # Step 1: Check pinned comments first
        if pinned_comments:
            comments_result = self._extract_from_pinned_comments(pinned_comments, missing_recipe=True, missing_instructions=True)
            comments_result['source_text_used'] = 'pinned_comments_only'
            
            # If comments provide complete recipe, return it
            if comments_result['missing_info'] == 'None':
                return comments_result
        
        # Step 2: Use video analysis + public knowledge
        return self._extract_from_video_with_public_knowledge(caption, video_description)
    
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
            merged['ingredients'] = comments_result['ingredients']
        
        # Fill in missing instructions from comments
        if missing_instructions and comments_result.get('instructions'):
            merged['instructions'] = comments_result['instructions']
        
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
        
        return merged
    
    def _complete_with_video_analysis(self, partial_result: Dict, video_description: str, caption: str) -> Dict:
        """Complete missing recipe information using video analysis + public knowledge"""
        
        missing_recipe = not partial_result.get('ingredients')
        missing_instructions = not partial_result.get('instructions')
        
        prompt = f"""
        Complete this partial recipe using video analysis and public cooking knowledge.
        
        Current recipe information:
        Title: {partial_result.get('title', 'Unknown')}
        Ingredients: {partial_result.get('ingredients', 'MISSING')}
        Instructions: {partial_result.get('instructions', 'MISSING')}
        
        Instagram caption: "{caption}"
        Video description: "{video_description}"
        
        Missing: {', '.join(['ingredients' if missing_recipe else '', 'instructions' if missing_instructions else '']).strip(', ')}
        
        Using the video description and public cooking knowledge, provide the missing information:
        - If ingredients are missing: determine appropriate ingredients and quantities for this type of recipe
        - If instructions are missing: determine appropriate cooking steps
        - If quantities are missing: provide typical quantities/ratios based on public knowledge
        
        Return JSON with:
        - title: Recipe name
        - ingredients: Complete ingredient list with quantities (one per line, separated by \\n)
        - instructions: Complete step-by-step instructions (each step separated by \\n\\n for readability)
        - confidence: Your confidence level (0-1)
        - source_text_used: "video_analysis + public_knowledge"
        - missing_info: "None" (since we're completing everything)
        - reasoning: How you determined the missing information
        """
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",  # 200x cheaper than GPT-4, excellent for recipe extraction
                messages=[
                    {"role": "system", "content": "You are a cooking expert. Use video analysis and public cooking knowledge to complete missing recipe information. Always return valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.2,
                response_format={"type": "json_object"}
            )
            
            result = response.choices[0].message.content
            parsed = self._parse_ai_response(result, f"{caption}\n{video_description}")
            parsed['source_text_used'] = 'video_analysis + public_knowledge'
            parsed['missing_info'] = 'None'
            return parsed
            
        except Exception as e:
            print(f"Video completion error: {e}")
            return partial_result
    
    def _extract_from_video_with_public_knowledge(self, caption: str, video_description: str) -> Dict:
        """Extract complete recipe from video using public knowledge"""
        
        prompt = f"""
        Analyze this Instagram video and determine the complete recipe using public cooking knowledge.
        
        Caption: "{caption}"
        Video description: "{video_description}"
        
        Based on the video content and public cooking knowledge, determine:
        - What ingredients are being used
        - Appropriate quantities/ratios for a typical serving
        - Step-by-step cooking instructions
        
        Return JSON with:
        - title: Recipe name (infer from video content)
        - ingredients: Complete ingredient list with typical quantities (one per line, separated by \\n)
        - instructions: Complete step-by-step cooking instructions (each step separated by \\n\\n for easy reading)
        - confidence: Your confidence level (0-1)
        - source_text_used: "video_analysis + public_knowledge"
        - missing_info: "None"
        - reasoning: How you determined the ingredients and instructions
        """
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",  # 200x cheaper than GPT-4, excellent for recipe extraction
                messages=[
                    {"role": "system", "content": "You are a cooking expert. Analyze video content and use public cooking knowledge to determine complete recipes. Always return valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.2,
                response_format={"type": "json_object"}
            )
            
            result = response.choices[0].message.content
            parsed = self._parse_ai_response(result, f"{caption}\n{video_description}")
            parsed['source_text_used'] = 'video_analysis + public_knowledge'
            parsed['missing_info'] = 'None'
            return parsed
            
        except Exception as e:
            print(f"Video extraction error: {e}")
            return self._fallback_extraction(f"{caption}\n{video_description}")
    
    def _merge_results(self, primary: Dict, secondary: Dict) -> Dict:
        """Merge two extraction results intelligently (legacy method for compatibility)"""
        merged = primary.copy()
        
        # Fill in missing ingredients
        if not merged['ingredients'] and secondary['ingredients']:
            merged['ingredients'] = secondary['ingredients']
        
        # Fill in missing instructions
        if not merged['instructions'] and secondary['instructions']:
            merged['instructions'] = secondary['instructions']
        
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

