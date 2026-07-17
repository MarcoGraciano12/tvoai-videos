class SafeVideo(dict):
    """
    Class representing a video that has successfully passed all checks 
    (duration, toxicity, watermark, safety, etc.) and is ready for rendering or processing.
    
    Inherits from dict to be natively JSON serializable by the standard json library.
    """
    def __init__(
        self,
        trend: str,
        local_file: str,
        post_id: str,
        author_id: str,
        created_at: str,
        text: str,
        name: str,
        username: str,
        media_url: str,
        duration_ms: int,
        preview_image_url: str
    ):
        super().__init__(
            trend=trend,
            local_file=local_file,
            post_id=post_id,
            author_id=author_id,
            created_at=created_at,
            text=text,
            name=name,
            username=username,
            media_url=media_url,
            duration_ms=duration_ms,
            preview_image_url=preview_image_url
        )

    @property
    def trend(self) -> str:
        return self["trend"]

    @property
    def local_file(self) -> str:
        return self["local_file"]

    @property
    def post_id(self) -> str:
        return self["post_id"]

    @property
    def author_id(self) -> str:
        return self["author_id"]

    @property
    def created_at(self) -> str:
        return self["created_at"]

    @property
    def text(self) -> str:
        return self["text"]

    @property
    def name(self) -> str:
        return self["name"]

    @property
    def username(self) -> str:
        return self["username"]

    @property
    def media_url(self) -> str:
        return self["media_url"]

    @property
    def duration_ms(self) -> int:
        return self["duration_ms"]

    @property
    def preview_image_url(self) -> str:
        return self["preview_image_url"]

    def __str__(self) -> str:
        return (
            f"Safe Video Found:  Trend:  {self.trend} ; "
            f"Post ID:  {self.post_id} ; Author:  {self.name} (@{self.username}) ; "
            f"Text:  {self.text} ; Media URL:  {self.media_url} ; "
            f"Duration:  {self.duration_ms} ms ; Local File:  {self.local_file}"
        )
