from pydantic import BaseModel
from typing import List, Optional, Dict, Any, Generic, TypeVar
from datetime import datetime

# Define a TypeVar for generic pagination
T = TypeVar('T')


class PaginationParams(BaseModel):
    """Pagination parameters for API requests"""
    page: int = 1
    limit: int = 20
    offset: Optional[int] = None


class PaginatedResponse(BaseModel, Generic[T]):
    """Generic paginated response wrapper"""
    data: List[T]
    total: int
    page: int
    limit: int
    has_next: bool
    has_prev: bool
    next_token: Optional[str] = None  # For MediaWiki continue tokens (converted to string)


class Artist(BaseModel):
    """Artist model"""
    title: str
    pageid: int
    namespace: int


class Album(BaseModel):
    """Album model"""
    title: str
    pageid: int
    namespace: int


class Song(BaseModel):
    """Song model"""
    title: str
    pageid: int
    namespace: int
    artist: Optional[str] = None
    album: Optional[str] = None


class Lyrics(BaseModel):
    """Lyrics model"""
    title: str
    lyrics: str
    artist: Optional[str] = None
    album: Optional[str] = None
    raw_content: Optional[str] = None


class SearchResult(BaseModel):
    """Search result model"""
    title: str
    pageid: int
    snippet: Optional[str] = None
    size: Optional[int] = None
    wordcount: Optional[int] = None


class WikiMezmurResponse(BaseModel):
    """Base response model for WikiMezmur API"""
    batchcomplete: Optional[bool] = None
    continue_data: Optional[Dict[str, Any]] = None
    query: Optional[Dict[str, Any]] = None
    error: Optional[Dict[str, Any]] = None
    
    class Config:
        # Allow field names that are Python keywords
        allow_population_by_field_name = True
        fields = {
            'continue_data': 'continue'
        }


class RichLyrics(BaseModel):
    """Rich lyrics model with HTML content"""
    title: str
    html_content: str
    artist: Optional[str] = None
    album: Optional[str] = None
    page_id: Optional[int] = None


class ErrorResponse(BaseModel):
    """Error response model"""
    error: str
    detail: Optional[str] = None
    status_code: int
