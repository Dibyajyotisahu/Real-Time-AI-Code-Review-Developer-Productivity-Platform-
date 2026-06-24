from motor.motor_asyncio import AsyncIOMotorClient
from beanie import init_beanie
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)
client: AsyncIOMotorClient = None


async def connect_db():
    global client
    logger.info("Connecting to MongoDB...")
    client = AsyncIOMotorClient(settings.MONGODB_URI)
    db = client[settings.MONGODB_DB_NAME]

    from app.models.user import User
    from app.models.repo import Repo
    from app.models.review import Review
    from app.models.comment import ReviewComment
    from app.models.rule import CustomRule
    from app.models.security_finding import SecurityFinding

    await init_beanie(
        database=db,
        document_models=[User, Repo, Review, ReviewComment, CustomRule, SecurityFinding],
    )
    logger.info("✅ MongoDB initialized with all models")


async def disconnect_db():
    global client
    if client:
        client.close()


def get_db():
    return client[settings.MONGODB_DB_NAME]