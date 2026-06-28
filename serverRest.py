import jwt
import datetime
from functools import wraps
from flask import Flask, request, jsonify
from chat_service import ChatService

app = Flask(__name__)
chat = ChatService()
SECRET = "secret123"


# ── JWT Helpers ───────────────────────────────────────

def generate_token(user_id):
    return jwt.encode({
        "user_id": user_id,
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=1)
    }, SECRET, algorithm="HS256")


def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            return jsonify({"error": "Missing token"}), 401

        token = auth_header.split(" ")[1]       # "Bearer <token>" → "<token>"
        try:
            payload = jwt.decode(token, SECRET, algorithms=["HS256"])
            request.user_id = payload["user_id"]  # attach to every request
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Token expired"}), 401
        except jwt.InvalidTokenError:
            return jsonify({"error": "Invalid token"}), 401

        return f(*args, **kwargs)
    return decorated


# ── Response Helpers ──────────────────────────────────

def error(msg, status=400):
    return jsonify({"error": msg}), status

def success(data, status=200):
    return jsonify(data), status


# ── Auth ──────────────────────────────────────────────

# POST /register
# Body: { userId, name }
# Returns: { token }
@app.post("/register")
def register():
    data = request.json
    if not data.get("userId") or not data.get("name"):
        return error("userId and name required")
    chat.createUser(data["userId"], data["name"])
    token = generate_token(data["userId"])
    return success({"token": token}, 201)


# ── Chats ─────────────────────────────────────────────

# POST /chats
# Body: { chatId, participants: [userId], isPrivate? }
@app.post("/chats")
@require_auth
def create_chat():
    data = request.json
    if not data.get("chatId") or not data.get("participants"):
        return error("chatId and participants required")

    # Always include the requester as a participant
    participants = list(set(data["participants"] + [request.user_id]))
    try:
        c = chat.createChat(data["chatId"], participants, data.get("isPrivate", True))
        return success(c.toDict(), 201)
    except Exception as e:
        return error(str(e))


# POST /chats/<chatId>/members
# Body: { userId }
@app.post("/chats/<chat_id>/members")
@require_auth
def add_member(chat_id):
    data = request.json
    if not data.get("userId"):
        return error("userId required")
    try:
        chat.addMember(data["userId"], chat_id)
        return success({"chatId": chat_id, "members": chat.getMembers(chat_id)})
    except Exception as e:
        return error(str(e))


# DELETE /chats/<chatId>/members/<userId>
@app.delete("/chats/<chat_id>/members/<user_id>")
@require_auth
def remove_member(chat_id, user_id):
    try:
        chat.removeMember(user_id, chat_id)
        return success({"chatId": chat_id, "members": chat.getMembers(chat_id)})
    except Exception as e:
        return error(str(e))


# ── Messages ──────────────────────────────────────────

# POST /chats/<chatId>/messages
# Body: { content, attachment? }
@app.post("/chats/<chat_id>/messages")
@require_auth
def send_message(chat_id):
    data = request.json
    if not data.get("content"):
        return error("content required")
    try:
        # sender_id comes from token — not from body
        msg, _ = chat.send(request.user_id, chat_id, data["content"], data.get("attachment"))
        return success(msg.toDict(), 201)
    except Exception as e:
        return error(str(e))


# GET /chats/<chatId>/messages?cursor=&page_size=
@app.get("/chats/<chat_id>/messages")
@require_auth
def get_history(chat_id):
    cursor = request.args.get("cursor", type=int)
    page_size = request.args.get("page_size", default=20, type=int)
    # user_id comes from token
    result = chat.getHistory(chat_id, request.user_id, cursor, page_size)
    return success({
        "messages": [m.toDict() for m in result["messages"]],
        "next_cursor": result["next_cursor"]
    })


# PUT /messages/<messageId>/read
@app.put("/messages/<message_id>/read")
@require_auth
def mark_as_read(message_id):
    chat.markAsRead(message_id, request.user_id)
    return success({"messageId": message_id, "status": "read"})


# GET /unread
@app.get("/unread")
@require_auth
def get_unread():
    # user_id from token — no need to pass in URL
    messages = chat.getUnreadMessages(request.user_id)
    return success({
        "count": len(messages),
        "messages": [m.toDict() for m in messages]
    })


if __name__ == "__main__":
    app.run(debug=True, port=5000, threaded=True)