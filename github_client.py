import httpx
import logging
from typing import Optional
from app.core.config import settings
from app.core.security import create_github_app_jwt

logger = logging.getLogger(__name__)

GITHUB_API = "https://api.github.com"


async def get_installation_token(installation_id: int) -> str:
    """Exchange GitHub App JWT for an installation access token."""
    app_jwt = create_github_app_jwt()
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{GITHUB_API}/app/installations/{installation_id}/access_tokens",
            headers={
                "Authorization": f"Bearer {app_jwt}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        resp.raise_for_status()
        return resp.json()["token"]


async def get_pr_diff(
    installation_id: int,
    owner: str,
    repo: str,
    pull_number: int,
) -> str:
    """Fetch the raw unified diff for a pull request."""
    token = await get_installation_token(installation_id)
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{GITHUB_API}/repos/{owner}/{repo}/pulls/{pull_number}",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github.diff",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        resp.raise_for_status()
        return resp.text


async def get_pr_files(
    installation_id: int,
    owner: str,
    repo: str,
    pull_number: int,
) -> list[dict]:
    """Get list of changed files with patches."""
    token = await get_installation_token(installation_id)
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{GITHUB_API}/repos/{owner}/{repo}/pulls/{pull_number}/files",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        resp.raise_for_status()
        return resp.json()


async def post_review_comment(
    installation_id: int,
    owner: str,
    repo: str,
    pull_number: int,
    commit_id: str,
    path: str,
    line: int,
    body: str,
) -> dict:
    """Post an inline review comment on a specific line of a PR diff."""
    token = await get_installation_token(installation_id)
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{GITHUB_API}/repos/{owner}/{repo}/pulls/{pull_number}/comments",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            json={
                "body": body,
                "commit_id": commit_id,
                "path": path,
                "line": line,
                "side": "RIGHT",
            },
        )
        resp.raise_for_status()
        return resp.json()


async def post_pr_review_summary(
    installation_id: int,
    owner: str,
    repo: str,
    pull_number: int,
    commit_id: str,
    body: str,
    event: str = "COMMENT",  # COMMENT | REQUEST_CHANGES | APPROVE
) -> dict:
    """Post a top-level PR review with a summary body."""
    token = await get_installation_token(installation_id)
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{GITHUB_API}/repos/{owner}/{repo}/pulls/{pull_number}/reviews",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            json={"commit_id": commit_id, "body": body, "event": event},
        )
        resp.raise_for_status()
        return resp.json()


async def get_file_content(
    installation_id: int,
    owner: str,
    repo: str,
    path: str,
    ref: str,
) -> Optional[str]:
    """Fetch raw file content at a specific commit ref."""
    token = await get_installation_token(installation_id)
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{GITHUB_API}/repos/{owner}/{repo}/contents/{path}",
            params={"ref": ref},
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github.raw+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.text