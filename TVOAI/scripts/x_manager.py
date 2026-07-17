"""
Module: x_manager.py
Author: Marco Graciano
Date: June 29, 2026
"""

import os
import re
import emoji
import logging
import requests
from .instance import text_classifier
from .json_manager import load_json, save_json


__logger = logging.getLogger(__name__)


# X API bearer token
__X_TOKEN = os.getenv("X_TOKEN")

# X API request configuration
BASE_URL = "https://api.x.com"
REQUEST_TIMEOUT = 10

# Precompiled text-cleaning patterns
__URL_PATTERN = re.compile(r"https?://\S+")
__MENTION_HASHTAG_PATTERN = re.compile(r"[@#](\w+)")
__WHITESPACE_PATTERN = re.compile(r"\s+")
__UNVERIFIED_TYPES = {None, "none", "blue"}


def get_trends(woe_id: str, max_trends: int) -> dict | None:
    """
    Fetch trending topics for a given location from the X API.

    Builds the request against the trends-by-woeid endpoint and returns the
    parsed JSON payload. We return None on any failure so the caller can
    react without dealing with exceptions itself.

    :param woe_id: Where On Earth ID identifying the target location.
    :param max_trends: Maximum number of trends to request.
    :return: Parsed JSON response as a dict, or None if the request fails.
    """
    url = f"{BASE_URL}/2/trends/by/woeid/{woe_id}"
    headers = {"Authorization": f"Bearer {__X_TOKEN}"}
    params = {
        "max_trends": max_trends,
        "trend.fields": "trend_name,tweet_count",
    }

    try:
        response = requests.get(url, headers=headers, params=params, timeout=REQUEST_TIMEOUT)

        if response.status_code == 200:
            data = response.json()
            __logger.info("Retrieved trends for woeid %s", woe_id)
            return data

        if response.status_code == 429:
            __logger.warning("Rate limit reached for woeid %s", woe_id)
            return None

        __logger.warning("Unexpected status %s for woeid %s", response.status_code, woe_id)
        return None

    except Exception as error:
        __logger.error("Unexpected error: %s", e)
        return None


def get_posts(trend: str, max_results: int) -> dict | None:
    """
    Search recent posts for a given trend from the X API.

    Builds a recent-search request filtering for Spanish posts with video,
    excluding retweets, replies and quotes. Returns the parsed JSON payload,
    or None on any failure so the caller can react without handling
    exceptions itself.

    :param trend: Trend term to search for. May contain a leading '#'.
    :param max_results: Maximum number of posts to return.
    :return: Parsed JSON response as a dict, or None if the request fails.
    """
    url = f"{BASE_URL}/2/tweets/search/recent"
    headers = {"Authorization": f"Bearer {__X_TOKEN}"}
    query = f"{trend} has:videos -is:retweet -is:reply -is:quote lang:es"
    params = {
        "query": query,
        "max_results": max_results,
        "expansions": "attachments.media_keys,author_id",
        "tweet.fields": "created_at,attachments,lang,possibly_sensitive",
        "media.fields": "duration_ms,height,width,preview_image_url,type,url,variants",
        "user.fields": "username,name,verified_type,public_metrics",
    }

    __logger.debug("Searching posts for trend %s with max_results %s", trend, max_results)

    try:
        response = requests.get(url, headers=headers, params=params, timeout=REQUEST_TIMEOUT)
        __logger.debug("Response status %s for trend %s", response.status_code, trend)

        if response.status_code == 200:
            data = response.json()
            __logger.info("Retrieved posts for trend %s", trend)
            return data

        if response.status_code == 429:
            __logger.warning("Rate limit reached for trend %s", trend)
            return None

        __logger.warning("Unexpected status %s for trend %s", response.status_code, trend)
        return None

    except Exception as e:
        __logger.error("Failed to search posts for trend %s: %s", trend, e)
        return None


def get_posts_for_trends(trends: list[str], max_results: int) -> dict | None:
    """
    Search recent posts for multiple trends from the X API.

    Builds a recent-search request joining the trends in an OR group,
    filtering for Spanish posts with video, excluding retweets, replies and
    quotes. Returns the parsed JSON payload, or None on any failure so the
    caller can react without handling exceptions itself.

    :param trends: List of trend terms to search for.
    :param max_results: Maximum number of posts to return.
    :return: Parsed JSON response as a dict, or None if the request fails.
    """
    if not trends:
        __logger.warning("Empty trends list provided to get_posts_for_trends")
        return None

    # Group trends inside parentheses joined with OR operator
    trends_group = f"({' OR '.join(trends)})"
    url = f"{BASE_URL}/2/tweets/search/recent"
    headers = {"Authorization": f"Bearer {__X_TOKEN}"}
    query = f"{trends_group} has:videos -is:retweet -is:reply -is:quote lang:es"
    params = {
        "query": query,
        "max_results": max_results,
        "expansions": "attachments.media_keys,author_id",
        "tweet.fields": "created_at,attachments,lang,possibly_sensitive",
        "media.fields": "duration_ms,height,width,preview_image_url,type,url,variants",
        "user.fields": "username,name,verified_type,public_metrics",
    }

    __logger.debug("Searching posts for trends group %s with max_results %s", trends_group, max_results)

    try:
        response = requests.get(url, headers=headers, params=params, timeout=REQUEST_TIMEOUT)
        __logger.debug("Response status %s for trends group %s", response.status_code, trends_group)

        if response.status_code == 200:
            data = response.json()
            __logger.info("Retrieved posts for trends group %s", trends_group)
            return data

        if response.status_code == 429:
            __logger.warning("Rate limit reached for trends group %s", trends_group)
            return None

        __logger.warning("Unexpected status %s for trends group %s", response.status_code, trends_group)
        return None

    except Exception as e:
        __logger.error("Failed to search posts for trends group %s: %s", trends_group, e)
        return None


def clean_text(text: str) -> str:
    """
    Clean social media text to improve classification results.

    Removes URLs, strips '@' and '#' symbols while keeping the following word,
    removes emojis, and normalizes whitespace and line breaks into single
    spaces.

    :param text: Raw text to clean.
    :return: Cleaned text with surrounding whitespace stripped.
    """
    clean = __URL_PATTERN.sub("", text)
    clean = __MENTION_HASHTAG_PATTERN.sub(r"\1", clean)
    clean = emoji.replace_emoji(clean, "")
    clean = __WHITESPACE_PATTERN.sub(" ", clean)
    return clean.strip()


def filtered_users(posts: dict):

    users = {}

    for user in posts.get("includes", {}).get("users", []):

        verified_type = user.get("verified_type")
        username = user.get("username")
        user_id = user.get("id")

        if verified_type not in __UNVERIFIED_TYPES:
            __logger.warning("Skipping verified organization account: %s (%s)", username, verified_type)
            continue

        if not user_id:
            __logger.warning("Skipping user without id: %s", username)
            continue

        users[user_id] = user
    
    return users


def __get_lowest_variant(variants: list):

    return max(
        (
            variant
            for variant in variants
            if variant.get("content_type") == "video/mp4" and "bit_rate" in variant
        ),
        key=lambda variant: variant["bit_rate"],
        default=None
    )


def filtered_resources(posts: dict, min_duration: float, max_duration: float):

    resources = {}

    for resource in posts.get("includes", {}).get("media", []):

        resource_type = resource.get("type")
        media_key = resource.get("media_key")

        if not media_key:
            __logger.warning("Skipping video without media_key")
            continue

        if resource_type != "video":
            __logger.debug("Skipping non-video media resource: media_key=%s, type=%s", media_key, resource_type)
            continue

        duration_ms = resource.get("duration_ms")

        if duration_ms is None:
            __logger.warning("Skipping video without duration: %s", media_key)
            continue

        duration_seconds = duration_ms / 1_000

        if not min_duration <= duration_seconds <= max_duration:
            __logger.debug("Skipping video outside duration range: media_key=%s, duration=%.2fs", media_key, duration_seconds)
            continue

        lowest_variant = __get_lowest_variant(resource.get("variants", []))

        if not lowest_variant:
            __logger.warning("Could not get a valid video variant for media_key=%s", media_key)
            continue

        resource['lowest_variant'] = lowest_variant

        resources[media_key] = resource

    return resources 


def filtered_posts(posts: list, users: dict, resources: dict):
    selected_posts = {}

    for post in posts:
        post_id = post.get("id")
        author_id = post.get("author_id")
        possibly_sensitive = post.get("possibly_sensitive")

        if possibly_sensitive:
            __logger.warning("Skipping sensitive post: post_id=%s, author_id=%s", post.get("id"), post.get("author_id"))
            continue

        user = users.get(author_id)

        if not user:
            __logger.warning("Skipping post because author was not found in filtered users: post_id=%s, author_id=%s", post_id, author_id)
            continue

        resource_keys = post.get("attachments", {}).get("media_keys", [])

        if not resource_keys:
            __logger.warning("Skipping post without media attachments: post_id=%s, author_id=%s", post_id, author_id)
            continue

        resource = resources.get(resource_keys[0])

        if not resource:
            __logger.warning(
                "Skipping post because media resource was not found or was filtered out: post_id=%s, author_id=%s, media_key=%s",
                post_id, author_id, resource_keys[0])
            continue

        # Normalize post text.
        post["text"] = clean_text(post["text"])

        # Enrich post with author data.
        post["name"] = user.get("name")
        post["username"] = user.get("username")

        # Enrich post with media data.
        post["media"] = resource.get("lowest_variant")
        post["duration_ms"] = resource.get("duration_ms")
        post["preview_image_url"] = resource.get("preview_image_url")

        # Save the processed post.
        selected_posts[post_id] = post

    return selected_posts


def clean_posts(posts: dict, min_duration: float, max_duration: float):

    users = filtered_users(posts)

    __logger.info("Filtered users available: %s", len(users))

    resources = filtered_resources(posts, min_duration, max_duration)

    __logger.info("Filtered video resources available: %s", len(resources))

    selected_posts = filtered_posts(posts.get("data", []), users, resources)

    __logger.info("Filtered posts available: %s", len(selected_posts))

    classified_posts = text_classifier.classify_posts(
        [(post_id, post["text"]) for post_id, post in selected_posts.items()]
    )

    available_posts = []

    for item in classified_posts:
        post_id = item["id"]
        is_toxic = item["target"]

        post = selected_posts.get(post_id)

        if not post:
            __logger.warning("Could not match classified result with selected post: post_id=%s", post_id)
            continue

        if is_toxic is None:
            __logger.warning("Missing toxicity classification for post_id=%s", post_id)
            continue

        if is_toxic:
            __logger.warning("Skipping toxic post: post_id=%s", post_id)
            continue

        available_posts.append(post)

    return available_posts
