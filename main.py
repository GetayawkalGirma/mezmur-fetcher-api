from fastapi import FastAPI, HTTPException, Query, Depends
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from typing import Optional
import uvicorn

from models import (
    Artist, Album, Song, Lyrics, RichLyrics, SearchResult, 
    PaginationParams, PaginatedResponse, ErrorResponse
)
from services import WikiMezmurService


# Global service instance
wiki_service = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    global wiki_service
    wiki_service = WikiMezmurService()
    yield
    if wiki_service:
        await wiki_service.close()


app = FastAPI(
    title="Mezmur Fetcher API",
    description="A FastAPI backend for fetching lyrics from WikiMezmur",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_wiki_service() -> WikiMezmurService:
    """Dependency to get the WikiMezmur service"""
    if wiki_service is None:
        raise HTTPException(status_code=500, detail="Service not initialized")
    return wiki_service


def get_pagination_params(
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(20, ge=1, le=100, description="Number of items per page")
) -> PaginationParams:
    """Get pagination parameters from query string"""
    offset = (page - 1) * limit if page > 1 else None
    return PaginationParams(page=page, limit=limit, offset=offset)


@app.get("/", response_model=dict)
async def root():
    """Root endpoint with API information"""
    return {
        "message": "Mezmur Fetcher API",
        "version": "1.0.0",
        "docs": "/docs",
        "endpoints": {
            "artists": "/artists",
            "albums": "/artists/{artist_name}/albums",
            "songs": "/albums/songs?album_title=...",
            "search_prefix": "/search/prefix",
            "search_full": "/search",
            "lyrics": "/lyrics/{song_title}",
            "lyrics_rich": "/lyrics/rich/{song_title}"
        }
    }


@app.get("/artists", response_model=PaginatedResponse[Artist])
async def get_artists(
    pagination: PaginationParams = Depends(get_pagination_params),
    continue_token: str = Query(None, description="Continue token from previous page"),
    service: WikiMezmurService = Depends(get_wiki_service)
):
    """Get all artists with pagination
    
    For pagination beyond page 1, use the continue_token from the previous response.
    Example: /artists?page=2&limit=20&continue_token=abc123
    """
    try:
        return await service.get_artists(pagination, continue_token)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/artists/{artist_name}/albums", response_model=PaginatedResponse[Album])
async def get_albums_by_artist(
    artist_name: str,
    pagination: PaginationParams = Depends(get_pagination_params),
    continue_token: str = Query(None, description="Continue token from previous page"),
    service: WikiMezmurService = Depends(get_wiki_service)
):
    """Get albums by a specific artist"""
    try:
        return await service.get_albums_by_artist(artist_name, pagination, continue_token)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/albums/songs", response_model=PaginatedResponse[Song])
async def get_songs_by_album(
    album_title: str = Query(..., description="Album title (e.g., Samuel Tesfamichael/Germa Mogeseh)"),
    pagination: PaginationParams = Depends(get_pagination_params),
    service: WikiMezmurService = Depends(get_wiki_service)
):
    """Get songs in a specific album"""
    try:
        return await service.get_songs_by_album(album_title, pagination)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/search/prefix", response_model=PaginatedResponse[SearchResult])
async def prefix_search(
    q: str = Query(..., description="Search query (searches titles starting with query)"),
    pagination: PaginationParams = Depends(get_pagination_params),
    continue_token: str = Query(None, description="Continue token from previous page"),
    service: WikiMezmurService = Depends(get_wiki_service)
):
    """Prefix search - fast search for titles starting with query (good for autocomplete)
    
    This searches only page titles that START with your query.
    Perfect for autocomplete functionality.
    """
    try:
        return await service.prefix_search(q, pagination, continue_token)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/search", response_model=PaginatedResponse[SearchResult])
async def search_songs(
    q: str = Query(..., description="Search query (searches anywhere in content)"),
    pagination: PaginationParams = Depends(get_pagination_params),
    continue_token: str = Query(None, description="Continue token from previous page"),
    service: WikiMezmurService = Depends(get_wiki_service)
):
    """Full text search - searches anywhere in page content (broader search)
    
    This searches both page titles and content for your query.
    Perfect for general search functionality.
    """
    try:
        return await service.search_songs(q, pagination, continue_token)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/lyrics/{song_title:path}", response_model=Lyrics)
async def get_lyrics(
    song_title: str,
    service: WikiMezmurService = Depends(get_wiki_service)
):
    """Get lyrics for a specific song
    
    The song_title should be in the format: Artist/Album/Song
    For example: Samuel_Tesfamichael/Misale_Yeleleh/Yekebere
    """
    try:
        return await service.get_lyrics(song_title)
    except Exception as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=404, detail=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/lyrics/rich/{song_title:path}", response_model=RichLyrics)
async def get_rich_lyrics(
    song_title: str,
    service: WikiMezmurService = Depends(get_wiki_service)
):
    """Get lyrics for a specific song with full HTML formatting
    
    This endpoint uses MediaWiki's parse API to return fully formatted HTML content
    that can be directly displayed in a web browser with proper styling.
    
    The song_title should be in the format: Artist/Album/Song
    For example: Samuel_Tesfamichael/Misale_Yeleleh/Yekebere
    """
    try:
        return await service.get_rich_lyrics(song_title)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Rich lyrics error: {str(e)}")


@app.get("/health", response_model=dict)
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "mezmur-fetcher-api"}


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
