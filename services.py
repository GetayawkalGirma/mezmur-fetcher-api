import httpx
from typing import List, Optional, Dict, Any
from models import (
    Artist, Album, Song, Lyrics, RichLyrics, SearchResult, 
    WikiMezmurResponse, PaginationParams, PaginatedResponse
)
import re
from urllib.parse import quote


class WikiMezmurService:
    """Service class for interacting with WikiMezmur API"""
    
    def __init__(self, mock_mode: bool = False):
        # WikiMezmur API URL - now using the correct URL
        self.base_url = "https://wikimezmur.org/api.php"
        self.mock_mode = mock_mode
        self.client = httpx.AsyncClient(timeout=30.0)
    
    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()
    
    def _get_mock_artists(self) -> List[Artist]:
        """Return mock artists data for testing"""
        return [
            Artist(title="Samuel_Tesfamichael", pageid=1, namespace=0),
            Artist(title="Tewodros_Kassahun", pageid=2, namespace=0),
            Artist(title="Mahmoud_Ahmed", pageid=3, namespace=0),
            Artist(title="Aster_Aweke", pageid=4, namespace=0),
        ]
    
    def _get_mock_albums(self, artist_name: str) -> List[Album]:
        """Return mock albums data for testing"""
        return [
            Album(title=f"{artist_name}/Misale_Yeleleh", pageid=10, namespace=0),
            Album(title=f"{artist_name}/Tizita", pageid=11, namespace=0),
            Album(title=f"{artist_name}/Ethiopia", pageid=12, namespace=0),
        ]
    
    def _get_mock_songs(self, album_title: str) -> List[Song]:
        """Return mock songs data for testing"""
        artist = album_title.split("/")[0] if "/" in album_title else "Unknown"
        album = album_title.split("/")[1] if "/" in album_title else album_title
        return [
            Song(title="Yekebere", pageid=20, namespace=0, artist=artist, album=album),
            Song(title="Tizita", pageid=21, namespace=0, artist=artist, album=album),
            Song(title="Ethiopia", pageid=22, namespace=0, artist=artist, album=album),
        ]
    
    def _get_mock_lyrics(self, song_title: str) -> Lyrics:
        """Return mock lyrics data for testing"""
        parts = song_title.split("/")
        artist = parts[0] if len(parts) > 0 else "Unknown"
        album = parts[1] if len(parts) > 1 else "Unknown"
        song = parts[2] if len(parts) > 2 else song_title
        
        return Lyrics(
            title=song,
            lyrics=f"Mock lyrics for {song} by {artist} from album {album}.\n\nThis is a placeholder until the correct WikiMezmur API URL is provided.",
            artist=artist,
            album=album,
            raw_content=f"Mock raw content for {song_title}"
        )

    async def _make_request(self, params: Dict[str, Any]) -> WikiMezmurResponse:
        """Make a request to the WikiMezmur API"""
        # Add common parameters
        params.update({
            "format": "json",
            "formatversion": "2",
            "origin": "*"
        })
        
        try:
            response = await self.client.get(self.base_url, params=params)
            response.raise_for_status()
            data = response.json()
            
            if "error" in data:
                raise Exception(f"API Error: {data['error']}")
            
            # Manually map the continue field since it's a Python keyword
            continue_data = data.get("continue")
            
            return WikiMezmurResponse(
                batchcomplete=data.get("batchcomplete"),
                continue_data=continue_data,
                query=data.get("query"),
                error=data.get("error")
            )
        except httpx.HTTPError as e:
            raise Exception(f"HTTP Error: {str(e)}")
        except Exception as e:
            raise Exception(f"Request failed: {str(e)}")
    
    async def get_artists(self, pagination: PaginationParams, continue_token: str = None) -> PaginatedResponse[Artist]:  # pyright: ignore[reportArgumentType]
        """Get all artists with pagination"""
        if self.mock_mode:
            # Return mock data
            all_artists = self._get_mock_artists()
            start_idx = (pagination.page - 1) * pagination.limit
            end_idx = start_idx + pagination.limit
            artists = all_artists[start_idx:end_idx]
            
            return PaginatedResponse(
                data=artists,
                total=len(all_artists),
                page=pagination.page,
                limit=pagination.limit,
                has_next=end_idx < len(all_artists),
                has_prev=pagination.page > 1
            )
        
        params = {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": "Category:Artist",
            "cmnamespace": "0",
            "cmlimit": str(pagination.limit)
        }
        
        # Add continue token if provided
        if continue_token:
            params["cmcontinue"] = continue_token
        
        response = await self._make_request(params)
        
        if not response.query or "categorymembers" not in response.query:
            return PaginatedResponse(
                data=[],
                total=0,
                page=pagination.page,
                limit=pagination.limit,
                has_next=False,
                has_prev=pagination.page > 1
            )
        
        artists = [
            Artist(
                title=item["title"],
                pageid=item["pageid"],
                namespace=item["ns"]
            )
            for item in response.query["categorymembers"]
        ]
        
        # Check if there are more results
        # MediaWiki has continue token if there are more results, regardless of batchcomplete
        has_next = response.continue_data is not None and "cmcontinue" in response.continue_data
        has_prev = continue_token is not None
        next_token = response.continue_data.get("cmcontinue") if response.continue_data else None
        
        return PaginatedResponse(
            data=artists,
            total=len(artists),  # MediaWiki doesn't provide total count easily
            page=pagination.page,
            limit=pagination.limit,
            has_next=has_next,
            has_prev=has_prev,
            next_token=next_token
        )
    
    def _normalize_name(self, name: str) -> str:
        """Normalize name to match WikiMezmur database format"""
        # Convert to title case (first letter of each word capitalized)
        return name.title()
    
    async def get_albums_by_artist(self, artist_name: str, pagination: PaginationParams, continue_token: str = None) -> PaginatedResponse[Album]:  # pyright: ignore[reportArgumentType]
        """Get albums by a specific artist"""
        if self.mock_mode:
            # Return mock data
            all_albums = self._get_mock_albums(artist_name)
            start_idx = (pagination.page - 1) * pagination.limit
            end_idx = start_idx + pagination.limit
            albums = all_albums[start_idx:end_idx]
            
            return PaginatedResponse(
                data=albums,
                total=len(all_albums),
                page=pagination.page,
                limit=pagination.limit,
                has_next=end_idx < len(all_albums),
                has_prev=pagination.page > 1
            )
        
        # Normalize the artist name to match database format
        normalized_artist = self._normalize_name(artist_name)
        # URL encode the artist name
        encoded_artist = quote(normalized_artist.replace(" ", "_"))
        
        # Use search instead of generator=links for better album discovery
        params = {
            "action": "query",
            "list": "search",
            "srsearch": f"{normalized_artist}/",
            "srnamespace": "0",
            "srlimit": str(pagination.limit * 3),  # Get more results to filter albums
            "srwhat": "title"
        }
        
        # Add continue token if provided
        if continue_token:
            params["sroffset"] = continue_token
        
        response = await self._make_request(params)
        
        if not response.query or "search" not in response.query:
            return PaginatedResponse(
                data=[],
                total=0,
                page=pagination.page,
                limit=pagination.limit,
                has_next=False,
                has_prev=pagination.page > 1
            )
        
        # Filter search results to find albums (pages with exactly 2 slashes: Artist/Album)
        albums = []
        for item in response.query["search"]:
            title = item["title"]
            # Check if this is an album (Artist/Album format - exactly one slash)
            if title.count("/") == 1 and title.startswith(f"{normalized_artist}/"):
                albums.append(Album(
                    title=title,
                    pageid=item["pageid"],
                    namespace=0
                ))
        
        # Limit to requested number of albums
        albums = albums[:pagination.limit]
        
        # Check if there are more results
        has_next = response.continue_data is not None and "sroffset" in response.continue_data
        has_prev = continue_token is not None
        next_token = str(response.continue_data.get("sroffset")) if response.continue_data and "sroffset" in response.continue_data else None
        
        return PaginatedResponse(
            data=albums,
            total=len(albums),
            page=pagination.page,
            limit=pagination.limit,
            has_next=has_next,
            has_prev=has_prev,
            next_token=next_token
        )
    
    async def get_songs_by_album(self, album_title: str, pagination: PaginationParams) -> PaginatedResponse[Song]:
        """Get songs in a specific album"""
        if self.mock_mode:
            # Return mock data
            all_songs = self._get_mock_songs(album_title)
            start_idx = (pagination.page - 1) * pagination.limit
            end_idx = start_idx + pagination.limit
            songs = all_songs[start_idx:end_idx]
            
            return PaginatedResponse(
                data=songs,
                total=len(all_songs),
                page=pagination.page,
                limit=pagination.limit,
                has_next=end_idx < len(all_songs),
                has_prev=pagination.page > 1
            )
        
        # URL encode the album title
        encoded_album = quote(album_title.replace(" ", "_"))
        
        params = {
            "action": "query",
            "generator": "links",
            "titles": encoded_album,
            "gplnamespace": "0",
            "gpllimit": str(pagination.limit),
            "prop": "info"
        }
        
        response = await self._make_request(params)
        
        if not response.query or "pages" not in response.query:
            return PaginatedResponse(
                data=[],
                total=0,
                page=pagination.page,
                limit=pagination.limit,
                has_next=False,
                has_prev=pagination.page > 1
            )
        
        songs = []
        pages = response.query["pages"]
        if isinstance(pages, dict):
            pages_list = list(pages.values())
        else:
            pages_list = pages
            
        for page_data in pages_list:
            # Extract artist and album from the title structure (Artist/Album/Song)
            title_parts = page_data["title"].split("/")
            artist = title_parts[0] if len(title_parts) > 0 else None
            album = title_parts[1] if len(title_parts) > 1 else None
            song_title = title_parts[2] if len(title_parts) > 2 else page_data["title"]
            
            songs.append(Song(
                title=song_title,
                pageid=page_data["pageid"],
                namespace=page_data["ns"],
                artist=artist,
                album=album
            ))
        
        return PaginatedResponse(
            data=songs,
            total=len(songs),
            page=pagination.page,
            limit=pagination.limit,
            has_next=False,
            has_prev=pagination.page > 1
        )
    
    async def prefix_search(self, query: str, pagination: PaginationParams, continue_token: str = None) -> PaginatedResponse[SearchResult]:  # pyright: ignore[reportArgumentType]
        """Prefix search - fast search for titles starting with query (good for autocomplete)"""
        if self.mock_mode:
            # Return mock search results
            mock_results = [
                SearchResult(title="Samuel_Tesfamichael/Misale_Yeleleh/Yekebere", pageid=20, snippet=f"Mock prefix search result for '{query}'"),
                SearchResult(title="Tewodros_Kassahun/Tizita/Tizita", pageid=21, snippet=f"Mock prefix search result for '{query}'"),
                SearchResult(title="Mahmoud_Ahmed/Ethiopia/Ethiopia", pageid=22, snippet=f"Mock prefix search result for '{query}'"),
            ]
            start_idx = (pagination.page - 1) * pagination.limit
            end_idx = start_idx + pagination.limit
            results = mock_results[start_idx:end_idx]
            
            return PaginatedResponse(
                data=results,
                total=len(mock_results),
                page=pagination.page,
                limit=pagination.limit,
                has_next=end_idx < len(mock_results),
                has_prev=pagination.page > 1
            )
        
        params = {
            "action": "query",
            "list": "prefixsearch",
            "pssearch": query,
            "psnamespace": "0",
            "pslimit": str(pagination.limit)
        }
        
        # Add continue token if provided
        if continue_token:
            params["psoffset"] = continue_token
        
        response = await self._make_request(params)
        
        if not response.query or "prefixsearch" not in response.query:
            return PaginatedResponse(
                data=[],
                total=0,
                page=pagination.page,
                limit=pagination.limit,
                has_next=False,
                has_prev=pagination.page > 1
            )
        
        search_results = [
            SearchResult(
                title=item["title"],
                pageid=item["pageid"],
                snippet=item.get("snippet"),
                size=item.get("size"),
                wordcount=item.get("wordcount")
            )
            for item in response.query["prefixsearch"]
        ]
        
        # Check if there are more results
        has_next = response.continue_data is not None and "psoffset" in response.continue_data
        has_prev = continue_token is not None
        next_token = str(response.continue_data.get("psoffset")) if response.continue_data and "psoffset" in response.continue_data else None
        
        return PaginatedResponse(
            data=search_results,
            total=len(search_results),
            page=pagination.page,
            limit=pagination.limit,
            has_next=has_next,
            has_prev=has_prev,
            next_token=next_token
        )

    async def search_songs(self, query: str, pagination: PaginationParams, continue_token: str = None) -> PaginatedResponse[SearchResult]:  # pyright: ignore[reportArgumentType]
        """Full text search - searches anywhere in page content (broader search)"""
        if self.mock_mode:
            # Return mock search results
            mock_results = [
                SearchResult(title="Samuel_Tesfamichael/Misale_Yeleleh/Yekebere", pageid=20, snippet=f"Mock search result for '{query}'"),
                SearchResult(title="Tewodros_Kassahun/Tizita/Tizita", pageid=21, snippet=f"Mock search result for '{query}'"),
                SearchResult(title="Mahmoud_Ahmed/Ethiopia/Ethiopia", pageid=22, snippet=f"Mock search result for '{query}'"),
            ]
            start_idx = (pagination.page - 1) * pagination.limit
            end_idx = start_idx + pagination.limit
            results = mock_results[start_idx:end_idx]
            
            return PaginatedResponse(
                data=results,
                total=len(mock_results),
                page=pagination.page,
                limit=pagination.limit,
                has_next=end_idx < len(mock_results),
                has_prev=pagination.page > 1
            )
        
        params = {
            "action": "query",
            "list": "search",
            "srsearch": query,
            "srnamespace": "0",
            "srlimit": str(pagination.limit)
        }
        
        # Add continue token if provided
        if continue_token:
            params["sroffset"] = continue_token
        
        response = await self._make_request(params)
        
        if not response.query or "search" not in response.query:
            return PaginatedResponse(
                data=[],
                total=0,
                page=pagination.page,
                limit=pagination.limit,
                has_next=False,
                has_prev=pagination.page > 1
            )
        
        search_results = [
            SearchResult(
                title=item["title"],
                pageid=item["pageid"],
                snippet=item.get("snippet"),
                size=item.get("size"),
                wordcount=item.get("wordcount")
            )
            for item in response.query["search"]
        ]
        
        # Check if there are more results
        has_next = response.continue_data is not None and "sroffset" in response.continue_data
        has_prev = continue_token is not None
        next_token = str(response.continue_data.get("sroffset")) if response.continue_data and "sroffset" in response.continue_data else None
        
        return PaginatedResponse(
            data=search_results,
            total=len(search_results),
            page=pagination.page,
            limit=pagination.limit,
            has_next=has_next,
            has_prev=has_prev,
            next_token=next_token
        )
    
    async def get_lyrics(self, song_title: str) -> Lyrics:
        """Get lyrics for a specific song"""
        if self.mock_mode:
            # Return mock lyrics
            return self._get_mock_lyrics(song_title)
        
        # URL encode the song title
        encoded_title = quote(song_title.replace(" ", "_"))
        
        params = {
            "action": "query",
            "prop": "revisions",
            "titles": encoded_title,
            "rvslots": "main",
            "rvprop": "content"
        }
        
        response = await self._make_request(params)
        
        if not response.query or "pages" not in response.query:
            raise Exception("Song not found")
        
        # Handle both dict and list formats for pages
        pages = response.query["pages"]
        if isinstance(pages, dict):
            page_data = list(pages.values())[0]
        else:  # It's a list
            page_data = pages[0]
        
        if "missing" in page_data:
            raise Exception("Song not found")
        
        if "revisions" not in page_data or not page_data["revisions"]:
            raise Exception("No content available for this song")
        
        # Get the raw content from the revision
        revision = page_data["revisions"][0]
        if "slots" in revision and "main" in revision["slots"]:
            raw_content = revision["slots"]["main"]["*"]
        elif "content" in revision:
            raw_content = revision["content"]
        else:
            raise Exception("No content found in revision")
        
        # Extract lyrics from the wikitext content
        lyrics = self._extract_lyrics_from_wikitext(raw_content)
        
        # Extract artist and album from title structure
        title_parts = song_title.split("/")
        artist = title_parts[0] if len(title_parts) > 0 else None
        album = title_parts[1] if len(title_parts) > 1 else None
        song_name = title_parts[2] if len(title_parts) > 2 else song_title
        
        return Lyrics(
            title=song_name,
            lyrics=lyrics,
            artist=artist,
            album=album,
            raw_content=raw_content
        )
    
    def _extract_lyrics_from_wikitext(self, wikitext: str) -> str:
        """Extract lyrics from MediaWiki wikitext content"""
        # Look for Lyrics= field in the template
        lyrics_match = re.search(r'Lyrics\s*=\s*(.*?)(?=\n\w+\s*=|\n\||$)', wikitext, re.DOTALL)
        
        if lyrics_match:
            lyrics = lyrics_match.group(1).strip()
            # Clean up MediaWiki formatting
            lyrics = re.sub(r'\[\[([^|\]]+)\|([^\]]+)\]\]', r'\2', lyrics)  # Remove links
            lyrics = re.sub(r'\[\[([^\]]+)\]\]', r'\1', lyrics)  # Remove simple links
            lyrics = re.sub(r"'''([^']+)'''", r'\1', lyrics)  # Remove bold formatting
            lyrics = re.sub(r"''([^']+)''", r'\1', lyrics)  # Remove italic formatting
            lyrics = re.sub(r'<[^>]+>', '', lyrics)  # Remove HTML tags
            return lyrics.strip()
        
        # If no Lyrics= field found, return the raw content
        return wikitext.strip()
    
    async def get_rich_lyrics(self, song_title: str) -> RichLyrics:
        """Get lyrics with full HTML formatting using MediaWiki parse API"""
        print(f"DEBUG: Received song_title: {song_title}")
        if self.mock_mode:
            # Extract artist and album from title structure
            title_parts = song_title.split("/")
            artist = title_parts[0] if len(title_parts) > 0 else None
            album = title_parts[1] if len(title_parts) > 1 else None
            song_name = title_parts[2] if len(title_parts) > 2 else song_title
            
            return RichLyrics(
                title=song_name,
                html_content=f"<div class='mock-lyrics'><h2>Mock Rich Lyrics for {song_name}</h2><p>This is mock HTML content for testing.</p><p>Artist: {artist}</p><p>Album: {album}</p></div>",
                artist=artist,
                album=album,
                page_id=12345
            )
        
        # URL encode the song title (keep original format for parse API)
        encoded_title = quote(song_title)
        
        params = {
            "action": "parse",
            "page": encoded_title,
            "prop": "text",
            "format": "json"
        }
        
        try:
            response = await self.client.get(self.base_url, params=params)
            response.raise_for_status()
            data = response.json()
            
            if "error" in data:
                raise Exception(f"API Error: {data['error']}")
            
            if "parse" not in data:
                raise Exception(f"Parse data not found. Response: {data}")
            
            if "text" not in data["parse"]:
                raise Exception(f"Text not found in parse data. Parse data: {data['parse']}")
            
            # Get the HTML content (without formatversion=2, text is an object with "*" key)
            html_content = data["parse"]["text"]["*"]
            
            # Extract page ID if available
            page_id = data["parse"].get("pageid")
            
            # Extract artist and album from title structure
            title_parts = song_title.split("/")
            artist = title_parts[0] if len(title_parts) > 0 else None
            album = title_parts[1] if len(title_parts) > 1 else None
            song_name = title_parts[2] if len(title_parts) > 2 else song_title
            
            return RichLyrics(
                title=song_name,
                html_content=html_content,
                artist=artist,
                album=album,
                page_id=page_id
            )
            
        except httpx.HTTPError as e:
            raise Exception(f"HTTP Error: {str(e)}")
        except Exception as e:
            raise Exception(f"Request failed: {str(e)}")
