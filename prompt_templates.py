# prompt_templates.py
STYLES = {
    "None": {
        "positive": "",
        "negative": ""
    },
    "Cinematic": {
        "positive": "cinematic lighting, movie still, highly detailed, 8k, ray tracing, depth of field, sharp focus, masterpiece",
        "negative": "cartoon, sketch, low resolution, blurry, text, watermark, bad anatomy, deformed"
    },
    "Anime": {
        "positive": "anime style, studio ghibli, makoto shinkai, vibrant colors, clean lines, high quality illustration",
        "negative": "photorealistic, 3d render, noisy, ugly, lowres"
    },
    "Cyberpunk": {
        "positive": "cyberpunk, neon lights, high tech, futuristic, dystopian, blade runner style, detailed mechanics",
        "negative": "rustic, historical, natural, low quality, blurry"
    },
    "Oil Painting": {
        "positive": "oil painting, brush strokes, texture, canvas, artstation, classic art style",
        "negative": "photo, digital art, smooth, 3d, realistic"
    }
}