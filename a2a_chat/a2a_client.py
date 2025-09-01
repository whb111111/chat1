
from __future__ import annotations
from typing import Any, Dict, List, Optional
import logging
from model import Order, Details, Logistics, Track, Receiver
from urllib.parse import urljoin
from a2a_chat.task_manager import TaskContext, get_task_manager
import json, os
from json import JSONDecodeError
import httpx

from uuid import uuid4
import redis
from a2a.client import A2ACardResolver, A2AClient
from a2a.types import (
    SendMessageRequest,
    MessageSendParams,
    TaskState
)

A2A_BASE_URL = os.getenv("A2A_BASE_URL")

logger = logging.getLogger(__name__)

REDIS_HOST = os.environ.get("REDIS_HOST", "120.133.37.233")
REDIS_PORT = os.environ.get("REDIS_PORT", 6379)
REDIS_DB = os.environ.get("REDIS_DB", 0)

redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=True)

def generate_id() -> str:
    return uuid4().hex

async def request_a2a(message: str, store_key: str) -> tuple[TaskState, str]:
    async with httpx.AsyncClient(timeout=20) as httpx_client:
        resolver = A2ACardResolver(
            httpx_client=httpx_client,
            base_url=A2A_BASE_URL
        )
        agent_card = await resolver.get_agent_card()
        logger.info(f"Fetched agent card: {agent_card}")

        client = A2AClient(
            httpx_client=httpx_client,
            agent_card=agent_card,
        )
        logger.info(f"A2AClient initialized.")
        send_message_payload: dict[str, any] = {
            "message": {
                "role": "user",
                "parts": [{"kind": "text", "text": message}],
                "message_id": generate_id() 
            }
        }

        context_id: str | None = None
        task_id: str | None = None
        payload = redis_client.get(store_key)
        if payload:
            try:
                context_info = json.loads(payload)
                context_id = context_info["context_id"]
                task_id = context_info["task_id"]
            except Exception as e:
                logger.error(f"Failed to loads context_info from payload: {e}")

        logger.info(f"Obtain context_id: {context_id}, task_id: {task_id}.")
        if context_id:
            send_message_payload["message"]["context_id"] = context_id
            logger.info(f"Set context_id: {context_id} to the send_message_payload")
        if task_id:
            send_message_payload["message"]["task_id"] = task_id
            logger.info(f"Set task_id: {task_id} to the send_message_payload")

        request = SendMessageRequest(
            id=generate_id(), params=MessageSendParams(**send_message_payload)
        )
        try:
            response = await client.send_message(request)
            logger.info(f"Response from A2A: {response}")
            root = response.root
            # If A2A returned a JSON-RPC error, handle gracefully and optionally retry without context
            if hasattr(root, "error") and getattr(root, "error") is not None:
                err = getattr(root, "error")
                code = getattr(err, "code", None)
                msg = getattr(err, "message", "")
                logger.warning(f"A2A returned error: code={code}, message={msg}")
                # If server says the task/context doesn't exist anymore, clear local cache and retry once
                if code in (-32001,-32602) or (isinstance(msg, str) and "does not exist" in msg):
                    try:
                        redis_client.delete(store_key)
                        logger.info(f"Cleared invalid A2A context for key: {store_key}")
                    except Exception as ce:
                        logger.warning(f"Failed to clear A2A context for key {store_key}: {ce}")
                    clean_payload = {
                        "message": {
                            "role": "user",
                            "parts": [{"kind": "text", "text": message}],
                            "message_id": generate_id(),
                        }
                    }
                    request = SendMessageRequest(id=generate_id(), params=MessageSendParams(**clean_payload))
                    response = await client.send_message(request)
                    logger.info(f"Retried A2A send_message: {response}")
                    root = response.root
                    if hasattr(root, "error") and getattr(root, "error") is not None:
                        err = getattr(root, "error")
                        logger.error(f"A2A retry still error: code={getattr(err,'code',None)}, message={getattr(err,'message','')}")
                        return TaskState.unknown, str(getattr(err, "message", ""))
                else:
                    return TaskState.unknown, str(msg)

            # Success path: proceed only if result exists
            if not hasattr(root, "result"):
                logger.error("A2A response is missing 'result' field after error handling.")
                return TaskState.unknown, ""
            result = root.result
            if result:
                state = result.status.state
                logger.info(f"**result.status.state: {state}")
                if isinstance(state, TaskState) and state == TaskState.completed:
                    # Successful completion
                    for artifact in result.artifacts:
                        for part in artifact.parts:
                            section = part.root
                            if section.kind == "data":
                                logger.info(f"**task state: {state}, data: {section.data}")
                                return (state, section.data)
                            
                elif isinstance(state, TaskState) and (state == TaskState.input_required or state == TaskState.working):
                    context_id = result.context_id
                    task_id = result.id
                    context_info = {"context_id": context_id, "task_id": task_id}
                    redis_client.set(store_key, json.dumps(context_info))
                    logger.info(f"Set key: {store_key}, context_info: {context_info}")
                    for part in result.status.message.parts:
                        section = part.root
                        if section.kind == "text":
                            logger.info(f"**task state: {state}, text: {section.text}")
                            return (state, section.text)

        except Exception as e:
            logger.error(f"Failed to request a2a server: {e}")
        return TaskState.unknown, ""
