"""
YouTube Learning Recommendations
Uses official YouTube Data API v3 when YOUTUBE_API_KEY is set.
Never invents videos or URLs.
"""
import os
import requests
from app.models import AppSetting

def get_recommendations(user, max_results=8):
    """Return real educational video recommendations based on user context."""
    api_key = os.getenv('YOUTUBE_API_KEY') or ''
    setting = AppSetting.query.filter_by(key='youtube_api_key').first()
    if setting and setting.value:
        api_key = setting.value
    
    profile = user.profile
    query_parts = ['educational tutorial']
    
    if profile and profile.exam:
        query_parts.append(profile.exam.name)
    
    # Default safe educational searches
    searches = [
        'JAMB mathematics tutorial',
        'WAEC physics past questions explanation',
        'SAT math practice strategies',
        'IELTS speaking tips',
        'NECO chemistry revision',
        'How to solve simultaneous equations',
        'Government constitution explained for students',
        'Biology cell structure tutorial'
    ]
    
    if not api_key:
        # Return empty with message - never invent videos
        return {
            'videos': [],
            'message': 'YouTube recommendations require a YouTube Data API key. Configure it in Admin Settings or YOUTUBE_API_KEY environment variable. No videos are invented.'
        }
    
    videos = []
    try:
        # Use official search
        search_query = ' '.join(query_parts[:3])
        url = 'https://www.googleapis.com/youtube/v3/search'
        params = {
            'part': 'snippet',
            'q': search_query,
            'type': 'video',
            'videoCategoryId': '27',  # Education
            'maxResults': max_results,
            'key': api_key,
            'relevanceLanguage': 'en',
            'safeSearch': 'strict'
        }
        resp = requests.get(url, params=params, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            for item in data.get('items', []):
                snippet = item['snippet']
                videos.append({
                    'id': item['id']['videoId'],
                    'title': snippet['title'],
                    'channel': snippet['channelTitle'],
                    'thumbnail': snippet['thumbnails'].get('medium', {}).get('url', ''),
                    'url': f"https://www.youtube.com/watch?v={item['id']['videoId']}",
                    'published': snippet.get('publishedAt', '')
                })
    except Exception as e:
        return {
            'videos': [],
            'message': f'Unable to fetch YouTube recommendations at this time. Please try again later. ({str(e)[:100]})'
        }
    
    return {'videos': videos, 'message': None}
