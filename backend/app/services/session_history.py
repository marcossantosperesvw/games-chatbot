"""Histórico do piloto. Cada par de mensagens concluído ocupa um item imutável."""

import asyncio
import json
import time
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import HTTPException, Request

from app.api.schemas import AssistantMessage, ChatRequest


def open_history(table: str):
    # O runtime Python do Lambda fornece o SDK. Execuções sem tabela dispensam boto3.
    import boto3
    from botocore.config import Config

    config = Config(connect_timeout=1, read_timeout=2, retries={"total_max_attempts": 1})
    return SessionHistory(boto3.client("dynamodb", config=config), table)


class SessionHistory:
    def __init__(self, client, table: str):
        self.client = client
        self.table = table

    def append(self, session: str, expires: int, request: ChatRequest, reply: AssistantMessage):
        now = time.time_ns()
        if now >= expires * 10**9:
            raise TimeoutError
        payload = {
            "conversation": str(request.conversation_id),
            "date": datetime.fromtimestamp(now / 10**9, timezone.utc).isoformat(),
            "messages": [
                {"id": str(uuid4()), "role": "user", "content": request.message},
                {"id": str(uuid4()), **reply.model_dump(mode="json")},
            ],
        }
        self.client.put_item(TableName=self.table, Item={
            "session_id": {"S": session},
            "turn_id": {"S": f"turn:{now:020d}-{uuid4()}"},
            "expires_at": {"N": str(expires)},
            "payload": {"S": json.dumps(payload, ensure_ascii=False)},
        })

    def restore(self, session: str):
        query = dict(TableName=self.table, ConsistentRead=True,
                     KeyConditionExpression="session_id = :session AND begins_with(turn_id, :prefix)",
                     ExpressionAttributeValues={":session": {"S": session}, ":prefix": {"S": "turn:"}})
        conversations = {}
        size = 0
        while True:
            page = self.client.query(**query)
            for item in page["Items"]:
                if int(item["expires_at"]["N"]) <= time.time():
                    continue
                raw = item["payload"]["S"]
                size += len(raw.encode())
                if size > 4_000_000:
                    raise OverflowError("Histórico excede o limite de resposta do piloto")
                turn = json.loads(raw)
                key = turn["conversation"]
                conversation = conversations.pop(key, None)
                if conversation is None:
                    title = " ".join(turn["messages"][0]["content"].split())
                    conversation = dict(id=key, title=title if len(title) <= 60 else title[:59] + "…",
                                        draft="", createdAt=turn["date"], messages=[])
                conversation["messages"].extend(turn["messages"])
                conversation["updatedAt"] = turn["date"]
                conversations[key] = conversation
            if not page.get("LastEvaluatedKey"):
                break
            query["ExclusiveStartKey"] = page["LastEvaluatedKey"]
        if not conversations:
            return None
        return dict(version=1, activeConversationId=next(reversed(conversations)),
                    conversations=list(reversed(conversations.values())))

    def reserve(self, session: str, expires: int, route: str, daily: int):
        """Os contadores globais sobrevivem a reinícios e novos cookies."""
        day = int(time.time()) // 86400
        for owner, limit, deadline in (
            (session, 30 if route == "chat" else 60, expires),
            (f"global:{day}", daily, (day + 1) * 86400),
        ):
            try:
                self.client.update_item(
                    TableName=self.table,
                    Key={"session_id": {"S": owner}, "turn_id": {"S": f"limit:{route}"}},
                    UpdateExpression="SET expires_at = :ttl ADD requests_used :one",
                    ConditionExpression="attribute_not_exists(requests_used) OR requests_used < :cap",
                    ExpressionAttributeValues={":ttl": {"N": str(deadline)}, ":one": {"N": "1"},
                                               ":cap": {"N": str(limit)}},
                )
            except self.client.exceptions.ConditionalCheckFailedException:
                return False
        return True


async def reserve_public_request(request: Request, route: str, daily: int):
    if not getattr(request.app.state, "public_access", False):
        return

    try:
        allowed = await asyncio.to_thread(request.app.state.history.reserve,
                                          *request.state.login, route, daily)
    except Exception:
        raise HTTPException(503, "Cota indisponível. Tente novamente mais tarde.") from None
    if not allowed:
        raise HTTPException(429, "Limite de uso atingido.", headers={"X-Chat-Error": "session_limit"})
