# Gemini Nano Banana AI Studio — image generation (Nano Banana / Nano Banana Pro)
# and video generation (Gemini Omni Flash) via the Google GenAI SDK.
import base64
import mimetypes
import time
import requests

try:
    from google import genai
    from google.genai import types
except ImportError:
    import subprocess
    subprocess.check_call(['pip', 'install', 'google-genai'])
    from google import genai
    from google.genai import types

# =============================================================================
# MODELS & CONSTANTS
# =============================================================================

MODELS = {
    'nano_banana_pro': {
        'id': 'gemini-3-pro-image',
        'name': 'Nano Banana Pro (Gemini 3 Pro Image)',
        'icon': '🍌✨',
        'description': 'Highest quality — 4K, text rendering, grounding, thinking',
        'max_resolution': '4K',
        'resolutions': ['1K', '2K', '4K'],
        'aspect_ratios': ['1:1', '5:4', '4:3', '3:2', '2:3', '3:4', '4:5', '9:16', '16:9', '21:9'],
        'supports_grounding': True,
        'supports_thinking': True,
    },
    'nano_banana': {
        'id': 'gemini-3.1-flash-image',
        'name': 'Nano Banana 2 (Gemini 3.1 Flash Image)',
        'icon': '🍌',
        'description': 'Fast, efficient image generation and editing',
        'max_resolution': '1K',
        'aspect_ratios': ['1:1', '5:4', '4:3', '3:2', '2:3', '3:4', '4:5', '9:16', '16:9', '21:9'],
    },
    'gemini_flash': {
        'id': 'gemini-3.1-flash-lite-image',
        'name': 'Nano Banana 2 Lite (Gemini 3.1 Flash Lite Image)',
        'icon': '⚡',
        'description': 'Fallback image generation model',
    },
    'omni': {
        'id': 'gemini-omni-1.2-flash',
        'name': 'Gemini Omni Flash',
        'icon': '🎬',
        'description': 'Video generation — 3 to 15 seconds, up to 4K, native audio',
    },
}

VALID_ASPECT_RATIOS = ['1:1', '5:4', '4:3', '3:2', '2:3', '3:4', '4:5', '9:16', '16:9', '21:9']
RATIO_TOLERANCE = 0.05

DEFAULT_AI_INSTRUCTIONS = (
    "Generate a high-quality, professional image. "
    "Keep all text legible and avoid watermarks or artifacts."
)

# =============================================================================
# HELPERS
# =============================================================================

def get_api_key():
    """Gemini API key from injected secrets."""
    try:
        return (secrets.get('GOOGLE_AI_API_KEY') or secrets.get('GEMINI_API_KEY')
                or secrets.get('GOOGLE_API_KEY'))
    except NameError:
        import os
        return (os.environ.get('GOOGLE_AI_API_KEY') or os.environ.get('GEMINI_API_KEY')
                or os.environ.get('GOOGLE_API_KEY'))

def save_binary_file(data, prefix='gemini', extension='png'):
    """Save binary data to a timestamped file and return the filename."""
    filename = f"{prefix}_{int(time.time() * 1000)}.{extension}"
    with open(filename, 'wb') as f:
        f.write(data)
    return filename

def download_image_as_base64(url):
    """Download an image URL and return {'data': b64, 'mime_type': ...}."""
    try:
        resp = requests.get(url, timeout=60)
        resp.raise_for_status()
        mime = resp.headers.get('Content-Type', 'image/png').split(';')[0]
        return {'data': base64.b64encode(resp.content).decode('utf-8'), 'mime_type': mime}
    except Exception as e:
        return {'error': str(e)}

def normalize_ratio(ratio_string):
    """Normalize a ratio string to the closest Gemini-supported aspect ratio."""
    ratio_string = str(ratio_string).strip().replace('x', ':').replace('/', ':')
    if ratio_string in VALID_ASPECT_RATIOS:
        return ratio_string
    try:
        w, h = ratio_string.split(':')
        numeric = float(w) / float(h)
    except (ValueError, ZeroDivisionError):
        return '1:1'
    best, best_diff = '1:1', float('inf')
    for r in VALID_ASPECT_RATIOS:
        rw, rh = r.split(':')
        diff = abs(numeric - float(rw) / float(rh))
        if diff < best_diff:
            best, best_diff = r, diff
    return best

def is_ratio_compatible(width, height):
    """Check whether width x height matches a Gemini-supported ratio."""
    if not width or not height or width <= 0 or height <= 0:
        return {'compatible': False, 'reason': 'invalid dimensions'}
    numeric = width / height
    for r in VALID_ASPECT_RATIOS:
        rw, rh = r.split(':')
        target = float(rw) / float(rh)
        if abs(numeric - target) / target <= RATIO_TOLERANCE:
            return {'compatible': True, 'matched_ratio': r, 'numeric_ratio': round(numeric, 4)}
    return {'compatible': False, 'numeric_ratio': round(numeric, 4)}

# =============================================================================
# IMAGE GENERATION USING SDK
# =============================================================================

def generate_image_sdk(prompt, image_url=None, aspect_ratio='1:1', resolution=None,
                       use_grounding=False, thinking_level=None, model_preference=None):
    """Generate or edit an image via the Google GenAI SDK with model fallback."""
    api_key = get_api_key()
    if not api_key:
        return {'status': 'error', 'message': 'Gemini API key not configured'}

    client = genai.Client(api_key=api_key)
    api_ratio = normalize_ratio(aspect_ratio)

    parts = [types.Part.from_text(text=prompt)]

    # Add image if provided
    if image_url:
        img_data = download_image_as_base64(image_url)
        if 'error' in img_data:
            return {'status': 'error', 'message': f'Failed to load image: {img_data["error"]}'}
        parts.append(types.Part.from_bytes(
            data=base64.b64decode(img_data['data']),
            mime_type=img_data['mime_type']
        ))

    contents = [types.Content(role='user', parts=parts)]

    # Build config
    image_config = types.ImageConfig(aspect_ratio=api_ratio)
    if resolution and model_preference == 'nano_banana_pro':
        image_config = types.ImageConfig(aspect_ratio=api_ratio, image_size=resolution)

    gen_config = types.GenerateContentConfig(
        response_modalities=['IMAGE', 'TEXT'],
        image_config=image_config
    )

    # Add grounding if requested
    tools = None
    if use_grounding:
        tools = [types.Tool(google_search=types.GoogleSearch())]

    # Try models in fallback order
    model_order = ['nano_banana_pro', 'nano_banana', 'gemini_flash']
    if model_preference and model_preference in model_order:
        model_order = [model_preference] + [m for m in model_order if m != model_preference]

    last_error = None
    attempts = []

    for model_key in model_order:
        model_info = MODELS.get(model_key)
        if not model_info:
            continue

        try:
            response = client.models.generate_content(
                model=model_info['id'],
                contents=contents,
                config=gen_config
            )

            # Extract image from response
            if response.candidates:
                for part in response.candidates[0].content.parts:
                    if hasattr(part, 'inline_data') and part.inline_data:
                        if part.inline_data.mime_type.startswith('image/'):
                            # Save to file
                            ext = mimetypes.guess_extension(part.inline_data.mime_type) or '.png'
                            filename = save_binary_file(part.inline_data.data, 'gemini_generated', ext.lstrip('.'))

                            text_response = None
                            for p in response.candidates[0].content.parts:
                                if hasattr(p, 'text') and p.text:
                                    text_response = p.text
                                    break

                            return {
                                'status': 'success',
                                'filename': filename,
                                'model': model_info['name'],
                                'model_icon': model_info['icon'],
                                'aspect_ratio': api_ratio,
                                'text_response': text_response,
                                'attempts': attempts + [{'model': model_info['name'], 'success': True}]
                            }

            attempts.append({'model': model_info['name'], 'success': False, 'reason': 'No image in response'})

        except Exception as e:
            last_error = str(e)
            attempts.append({'model': model_info['name'], 'success': False, 'reason': last_error})

    return {
        'status': 'error',
        'message': f'All models failed. Last error: {last_error}',
        'attempts': attempts
    }

# =============================================================================
# VIDEO GENERATION
# =============================================================================

def generate_video_sdk(prompt, image_url=None, aspect_ratio='16:9', duration=8, resolution='720p'):
    """Generate a video with Gemini Omni Flash. Google shut down the Veo preview models in October 2026."""
    api_key = get_api_key()
    if not api_key:
        return {'status': 'error', 'message': 'Gemini API key not configured'}

    client = genai.Client(api_key=api_key)
    model_info = MODELS['omni']

    if aspect_ratio not in ['16:9', '9:16']:
        aspect_ratio = '16:9'
    duration = min(max(int(duration), 3), 15)

    content = [{'type': 'text', 'text': prompt}]
    if image_url:
        img_data = download_image_as_base64(image_url)
        if 'error' in img_data:
            return {'status': 'error', 'message': f'Failed to load image: {img_data["error"]}'}
        content.insert(0, {'type': 'image', 'data': img_data['data'], 'mime_type': img_data['mime_type']})

    try:
        interaction = client.interactions.create(
            model=model_info['id'],
            input=content,
            response_format={
                'type': 'video',
                'aspect_ratio': aspect_ratio,
                'resolution': resolution,
                'duration': f'{duration}s',
                'delivery': 'uri'  # inline delivery stops at 4 MB
            }
        )
        video = interaction.output_video
        if not video or not video.uri:
            return {'status': 'error', 'message': 'No video in response', 'model': model_info['name']}

        file_name = 'files/' + video.uri.split('/')[-1].split(':')[0].split('?')[0]
        for _ in range(120):  # 10 minutes max
            state = client.files.get(name=file_name).state.name
            if state == 'ACTIVE':
                break
            if state == 'FAILED':
                return {'status': 'error', 'message': 'Video generation failed', 'model': model_info['name']}
            time.sleep(5)
        else:
            return {'status': 'error', 'message': 'Video generation timed out after 10 minutes', 'model': model_info['name']}

        filename = save_binary_file(client.files.download(file=video.uri), 'gemini_video', 'mp4')
        return {
            'status': 'success',
            'filename': filename,
            'model': model_info['name'],
            'model_icon': model_info['icon'],
            'duration': duration,
            'aspect_ratio': aspect_ratio,
            'resolution': resolution
        }
    except Exception as e:
        return {'status': 'error', 'message': str(e), 'model': model_info['name']}

# =============================================================================
# AI STUDIO MODE
# =============================================================================

def ai_studio_create(prompt, image_url=None, aspect_ratio='1:1', resolution='4K',
                     use_grounding=True, thinking_level='high', temperature=1.0):
    """Full AI Studio creative experience with all features."""
    full_prompt = DEFAULT_AI_INSTRUCTIONS + '\n\n' + prompt

    return generate_image_sdk(
        prompt=full_prompt,
        image_url=image_url,
        aspect_ratio=aspect_ratio,
        resolution=resolution,
        use_grounding=use_grounding,
        thinking_level=thinking_level,
        model_preference='nano_banana_pro'
    )

# =============================================================================
# MAIN ENTRY POINT
# =============================================================================

def run(action, **kwargs):
    """
    Gemini Nano Banana AI Studio v5.15.0 - Main entry point.

    Actions:
    - generate_image: Generate/edit image (prompt required, image_url optional)
    - resize_for_ratio: Resize image to aspect ratio (image_url, aspect_ratio required)
    - ai_studio_create: Full AI Studio experience with grounding & controls
    - generate_video: Create video with Gemini Omni Flash (prompt required, paid API key required)
    - check_ratio_compatible: Check if ratio works with Gemini
    - get_models: List available models
    - get_valid_ratios: List Gemini-compatible ratios
    """

    try:
        if action == 'generate_image':
            prompt = kwargs.get('prompt', '')
            image_url = kwargs.get('image_url')
            aspect_ratio = kwargs.get('aspect_ratio', '1:1')
            resolution = kwargs.get('resolution', '2K')
            model = kwargs.get('model', 'nano_banana_pro')
            custom_instructions = kwargs.get('custom_instructions', '')
            use_grounding = kwargs.get('use_grounding', False)

            full_prompt = DEFAULT_AI_INSTRUCTIONS + '\n\n' + prompt
            if custom_instructions:
                full_prompt += '\n\n' + custom_instructions

            return generate_image_sdk(
                prompt=full_prompt,
                image_url=image_url,
                aspect_ratio=aspect_ratio,
                resolution=resolution,
                use_grounding=use_grounding,
                model_preference=model
            )

        elif action == 'resize_for_ratio':
            image_url = kwargs.get('image_url')
            aspect_ratio = kwargs.get('aspect_ratio', '1:1')
            resolution = kwargs.get('resolution', '2K')
            model = kwargs.get('model', 'nano_banana_pro')
            custom_instructions = kwargs.get('custom_instructions', '')

            if not image_url:
                return {'status': 'error', 'message': 'image_url is required'}

            api_ratio = normalize_ratio(aspect_ratio)
            prompt = f"{DEFAULT_AI_INSTRUCTIONS}\n\nResize this image to {api_ratio} aspect ratio. Preserve all subjects and extend the background naturally where needed."
            if custom_instructions:
                prompt += f'\n\n{custom_instructions}'

            result = generate_image_sdk(
                prompt=prompt,
                image_url=image_url,
                aspect_ratio=api_ratio,
                resolution=resolution,
                model_preference=model
            )
            result['target_ratio'] = api_ratio
            return result

        elif action == 'ai_studio_create':
            return ai_studio_create(
                prompt=kwargs.get('prompt', ''),
                image_url=kwargs.get('image_url'),
                aspect_ratio=kwargs.get('aspect_ratio', '1:1'),
                resolution=kwargs.get('resolution', '4K'),
                use_grounding=kwargs.get('use_grounding', True),
                thinking_level=kwargs.get('thinking_level', 'high'),
                temperature=kwargs.get('temperature', 1.0)
            )

        elif action == 'generate_video':
            prompt = kwargs.get('prompt', '')
            image_url = kwargs.get('image_url')
            aspect_ratio = kwargs.get('aspect_ratio', '16:9')
            duration = kwargs.get('duration', 8)
            resolution = kwargs.get('resolution', '720p')

            if not prompt:
                return {'status': 'error', 'message': 'prompt is required'}

            return generate_video_sdk(prompt, image_url, aspect_ratio, duration, resolution)

        elif action == 'check_ratio_compatible':
            width = kwargs.get('width')
            height = kwargs.get('height')
            ratio_string = kwargs.get('ratio_string')

            if ratio_string:
                api_ratio = normalize_ratio(ratio_string)
                return {
                    'status': 'success',
                    'input': ratio_string,
                    'normalized': api_ratio,
                    'compatible': api_ratio in VALID_ASPECT_RATIOS
                }
            elif width and height:
                result = is_ratio_compatible(width, height)
                result['status'] = 'success'
                return result
            else:
                return {'status': 'error', 'message': 'Provide width+height or ratio_string'}

        elif action == 'get_models':
            return {
                'status': 'success',
                'models': {
                    key: {
                        'name': m['name'],
                        'icon': m['icon'],
                        'description': m['description'],
                        'max_resolution': m.get('max_resolution'),
                        'resolutions': m.get('resolutions'),
                        'aspect_ratios': m.get('aspect_ratios'),
                        'supports_grounding': m.get('supports_grounding', False),
                        'supports_thinking': m.get('supports_thinking', False)
                    }
                    for key, m in MODELS.items()
                },
                'image_models': ['nano_banana', 'nano_banana_pro', 'gemini_flash'],
                'video_models': ['omni'],
                'fallback_order': ['nano_banana_pro', 'nano_banana', 'gemini_flash']
            }

        elif action == 'get_valid_ratios':
            return {
                'status': 'success',
                'ratios': VALID_ASPECT_RATIOS,
                'tolerance': f'{RATIO_TOLERANCE * 100}%',
                'social_media': {
                    '1:1': 'Instagram Feed, Facebook, Profile pics',
                    '4:5': 'Instagram Portrait, Facebook Portrait',
                    '3:4': 'Instagram Tall (2025 grid)',
                    '9:16': 'Stories, Reels, TikTok, Shorts',
                    '16:9': 'YouTube, LinkedIn, Twitter/X',
                    '2:3': 'Pinterest Pins'
                },
                'video': ['16:9', '9:16']
            }

        else:
            return {
                'status': 'error',
                'message': f'Unknown action: {action}',
                'available_actions': [
                    'generate_image', 'resize_for_ratio', 'ai_studio_create',
                    'generate_video', 'check_ratio_compatible',
                    'get_models', 'get_valid_ratios'
                ]
            }

    except Exception as e:
        import traceback
        return {'status': 'error', 'message': str(e), 'action': action, 'traceback': traceback.format_exc()}
