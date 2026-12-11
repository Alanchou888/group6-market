import logging
import os
from datetime import datetime, timezone

from pymongo import ASCENDING, MongoClient
from pymongo.errors import PyMongoError

logger = logging.getLogger(__name__)


class BehaviorStore:
    def __init__(self, timeout_ms=300):
        self.client = None
        self.collection = None
        self.indexed = False
        if os.getenv("MONGO_HOST"):
            self.client = MongoClient(
                host=os.environ["MONGO_HOST"], port=int(os.getenv("MONGO_PORT", "27017")),
                username=os.getenv("MONGO_USER"), password=os.getenv("MONGO_PASSWORD"),
                authSource="admin", serverSelectionTimeoutMS=timeout_ms, connectTimeoutMS=timeout_ms,
                socketTimeoutMS=timeout_ms, waitQueueTimeoutMS=timeout_ms, tz_aware=True,
                retryWrites=False, retryReads=False,
            )
            self.collection = self.client[os.getenv("MONGO_DATABASE", "market_behavior")].user_actions

    def initialize(self):
        if self.collection is None:
            return
        try:
            self.collection.create_index("event_id", unique=True)
            self.collection.create_index([("action", ASCENDING), ("timestamp", ASCENDING)])
            self.collection.create_index([("product_id", ASCENDING), ("timestamp", ASCENDING)])
            self.indexed = True
        except PyMongoError:
            logger.warning("Behavior index initialization unavailable")

    def record(self, event_id, action, session_id, user_id=None, **fields):
        if self.collection is None:
            return False
        if not self.indexed:
            self.initialize()
            if not self.indexed:
                return False
        document = dict(event_id=event_id, action=action, session_id=session_id,
                        user_id=user_id, timestamp=datetime.now(timezone.utc), **fields)
        try:
            self.collection.update_one({"event_id": event_id}, {"$setOnInsert": document}, upsert=True)
            return True
        except PyMongoError:
            logger.warning("Behavior write unavailable for action %s", action)
            return False

    def close(self):
        if self.client is not None:
            self.client.close()
