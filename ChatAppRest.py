import collections
import uuid
import time
from dataclasses import dataclass, field
from typing import Optional

class User:
    def __init__(self, userId, name):
        self.id = userId
        self.name = name

class UserStore:
    def __init__(self):
        self.store = {}

    def addUser(self, userId, name):
        self.store[userId] = User(userId=userId, name=name)

    def removeUser(self, userId):
        self.store.pop(userId, None)

    def get(self, userId):
        return self.store.get(userId)


class Message:
    def __init__(self, messageId, content, senderId, chatId, timestamp,
                 sent=False, read=False, attachment=None):
        self.messageId = messageId
        self.content = content
        self.senderId = senderId
        self.chatId = chatId
        self.timestamp = timestamp
        self.attachment = attachment
        self.sent = sent
        self.read = read

    def markAsSent(self):
        self.sent = True

    def markAsRead(self):
        self.read = True

    def toDict(self):
        return {
            "messageId": self.messageId,
            "content": self.content,
            "senderId": self.senderId,
            "chatId": self.chatId,
            "timestamp": self.timestamp,
            "sent": self.sent,
            "read": self.read,
            "attachment": self.attachment
        }


class MessageStore:
    def __init__(self):
        self.store = collections.defaultdict(list)  # { userId: [Message] }

    def add(self, message, userId):
        self.store[userId].append(message)

    def getUnreadMessages(self, userId):
        unread = [m for m in self.store[userId] if not m.sent]
        return sorted(unread, key=lambda x: x.timestamp, reverse=True)

    def getHistory(self, chatId, userId, cursor=None, page_size=20):
        msgs = [m for m in self.store[userId] if m.chatId == chatId]
        if cursor:
            msgs = [m for m in msgs if m.timestamp < cursor]
        msgs = sorted(msgs, key=lambda x: x.timestamp, reverse=True)
        page = msgs[:page_size]
        return {
            "messages": page,
            "next_cursor": page[-1].timestamp if len(page) == page_size else None
        }

    def getById(self, messageId, userId):
        return next((m for m in self.store[userId] if m.messageId == messageId), None)


class Chat:
    def __init__(self, chatId, isPrivate=True):
        self.chatId = chatId
        self.members = {}
        self.isPrivate = isPrivate

    def addMembers(self, members, initial=False):
        if self.isPrivate and not initial:
            raise Exception('Cannot add members to a private chat')
        for user in members:
            self.members[user.id] = user

    def removeMembers(self, ids):
        if self.isPrivate:
            raise Exception('Cannot remove members from a private chat')
        for id in ids:
            self.members.pop(id, None)

    def toDict(self):
        return {
            "chatId": self.chatId,
            "isPrivate": self.isPrivate,
            "members": list(self.members.keys())
        }


class ChatStore:
    def __init__(self):
        self.store = {}

    def add(self, chat):
        self.store[chat.chatId] = chat

    def get(self, chatId):
        return self.store.get(chatId)


class ChatService:
    def __init__(self):
        self.chatStore = ChatStore()
        self.messageStore = MessageStore()
        self.userStore = UserStore()

    def createUser(self, userId, name):
        self.userStore.addUser(userId, name)
        return self.userStore.get(userId)

    def createChat(self, chatId, participants, isPrivate=True):
        chat = Chat(chatId=chatId, isPrivate=isPrivate)
        users = [self.userStore.get(uid) for uid in participants if self.userStore.get(uid)]
        chat.addMembers(users, initial=True)
        self.chatStore.add(chat)
        return chat

    def send(self, senderId, chatId, content, attachment=None):
        chat = self.chatStore.get(chatId)
        if not chat:
            raise Exception("Chat not found")
        if senderId not in chat.members:
            raise Exception("Sender is not a member of this chat")

        msg = Message(
            messageId=str(uuid.uuid4()),
            content=content,
            senderId=senderId,
            chatId=chatId,
            timestamp=int(time.time() * 1000),
            attachment=attachment
        )
        recipient_ids = [uid for uid in chat.members if uid != senderId]
        for receiverId in recipient_ids:
            self.messageStore.add(msg, receiverId)
        msg.markAsSent()
        return msg, recipient_ids

    def getHistory(self, chatId, userId, cursor=None, page_size=20):
        return self.messageStore.getHistory(chatId, userId, cursor, page_size)

    def getUnreadMessages(self, userId):
        return self.messageStore.getUnreadMessages(userId)

    def markAsRead(self, messageId, userId):
        msg = self.messageStore.getById(messageId, userId)
        if msg:
            msg.markAsRead()

    def addMember(self, userId, chatId):
        user = self.userStore.get(userId)
        if not user:
            raise Exception("User not found")
        self.chatStore.get(chatId).addMembers([user])

    def removeMember(self, userId, chatId):
        self.chatStore.get(chatId).removeMembers([userId])

    def getMembers(self, chatId):
        chat = self.chatStore.get(chatId)
        return list(chat.members.keys()) if chat else []