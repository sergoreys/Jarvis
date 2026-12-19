package ru.nexus.studio;

import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteOpenHelper;

import java.util.ArrayList;
import java.util.List;

public final class ConversationStore extends SQLiteOpenHelper {
    private static final String DATABASE_NAME = "jarvis_conversations.db";
    private static final int DATABASE_VERSION = 1;
    private static final int MAX_MESSAGE_LENGTH = 10000;

    public static final class Conversation {
        public final long id;
        public final String title;

        Conversation(long id, String title) {
            this.id = id;
            this.title = title;
        }
    }

    public static final class Message {
        public final String role;
        public final String content;

        Message(String role, String content) {
            this.role = role;
            this.content = content;
        }
    }

    public ConversationStore(Context context) {
        super(context, DATABASE_NAME, null, DATABASE_VERSION);
    }

    @Override
    public void onConfigure(SQLiteDatabase db) {
        super.onConfigure(db);
        db.setForeignKeyConstraintsEnabled(true);
    }

    @Override
    public void onCreate(SQLiteDatabase db) {
        db.execSQL("CREATE TABLE conversations (" +
                "id INTEGER PRIMARY KEY AUTOINCREMENT," +
                "title TEXT NOT NULL," +
                "updated_at INTEGER NOT NULL)");
        db.execSQL("CREATE TABLE messages (" +
                "id INTEGER PRIMARY KEY AUTOINCREMENT," +
                "conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE," +
                "role TEXT NOT NULL CHECK(role IN ('user','assistant'))," +
                "content TEXT NOT NULL," +
                "created_at INTEGER NOT NULL)");
        db.execSQL("CREATE INDEX messages_conversation_idx ON messages(conversation_id,id)");
    }

    @Override
    public void onUpgrade(SQLiteDatabase db, int oldVersion, int newVersion) {
        throw new IllegalStateException("Unsupported conversation database upgrade: " + oldVersion);
    }

    public long createConversation() {
        ContentValues values = new ContentValues();
        values.put("title", "Новый диалог");
        values.put("updated_at", System.currentTimeMillis());
        return getWritableDatabase().insertOrThrow("conversations", null, values);
    }

    public boolean containsConversation(long id) {
        try (Cursor cursor = getReadableDatabase().rawQuery(
                "SELECT 1 FROM conversations WHERE id=?", new String[]{Long.toString(id)})) {
            return cursor.moveToFirst();
        }
    }

    public void renameConversation(long id, String title) {
        String normalized = title == null ? "" : title.trim();
        if (normalized.isEmpty() || normalized.length() > 80) {
            throw new IllegalArgumentException("Название должно содержать от 1 до 80 символов.");
        }
        ContentValues values = new ContentValues();
        values.put("title", normalized);
        values.put("updated_at", System.currentTimeMillis());
        if (getWritableDatabase().update("conversations", values, "id=?",
                new String[]{Long.toString(id)}) == 0) {
            throw new IllegalArgumentException("Диалог не найден.");
        }
    }

    public void deleteConversation(long id) {
        if (getWritableDatabase().delete("conversations", "id=?",
                new String[]{Long.toString(id)}) == 0) {
            throw new IllegalArgumentException("Диалог не найден.");
        }
    }

    public List<Conversation> searchConversations(String query) {
        String pattern = "%" + (query == null ? "" : query.trim()) + "%";
        List<Conversation> result = new ArrayList<>();
        try (Cursor cursor = getReadableDatabase().rawQuery(
                "SELECT c.id,c.title FROM conversations c " +
                        "WHERE c.title LIKE ? OR EXISTS (" +
                        "SELECT 1 FROM messages m WHERE m.conversation_id=c.id AND m.content LIKE ?) " +
                        "ORDER BY c.updated_at DESC,c.id DESC LIMIT 200",
                new String[]{pattern, pattern})) {
            while (cursor.moveToNext()) {
                result.add(new Conversation(cursor.getLong(0), cursor.getString(1)));
            }
        }
        return result;
    }

    public List<Message> messages(long conversationId) {
        List<Message> result = new ArrayList<>();
        try (Cursor cursor = getReadableDatabase().rawQuery(
                "SELECT role,content FROM (" +
                        "SELECT id,role,content FROM messages WHERE conversation_id=? " +
                        "ORDER BY id DESC LIMIT 200) ORDER BY id ASC",
                new String[]{Long.toString(conversationId)})) {
            while (cursor.moveToNext()) {
                result.add(new Message(cursor.getString(0), cursor.getString(1)));
            }
        }
        return result;
    }

    public void addMessage(long conversationId, String role, String content) {
        validateMessage(role, content);

        SQLiteDatabase db = getWritableDatabase();
        db.beginTransaction();
        try {
            if (!containsConversation(conversationId)) {
                throw new IllegalArgumentException("Диалог не найден.");
            }
            insertMessage(db, conversationId, role, content);
            db.setTransactionSuccessful();
        } finally {
            db.endTransaction();
        }
    }

    public void addExchange(long conversationId, String userMessage, String assistantMessage) {
        validateMessage("user", userMessage);
        validateMessage("assistant", assistantMessage);
        SQLiteDatabase db = getWritableDatabase();
        db.beginTransaction();
        try {
            if (!containsConversation(conversationId)) {
                throw new IllegalArgumentException("Диалог не найден.");
            }
            insertMessage(db, conversationId, "user", userMessage);
            insertMessage(db, conversationId, "assistant", assistantMessage);
            db.setTransactionSuccessful();
        } finally {
            db.endTransaction();
        }
    }

    private static void validateMessage(String role, String content) {
        if (!"user".equals(role) && !"assistant".equals(role)) {
            throw new IllegalArgumentException("Неизвестная роль сообщения.");
        }
        if (content == null || content.trim().isEmpty() || content.length() > MAX_MESSAGE_LENGTH) {
            throw new IllegalArgumentException("Сообщение должно содержать от 1 до 10 000 символов.");
        }
    }

    private static void insertMessage(SQLiteDatabase db, long conversationId, String role, String content) {
        ContentValues message = new ContentValues();
        message.put("conversation_id", conversationId);
        message.put("role", role);
        message.put("content", content);
        message.put("created_at", System.currentTimeMillis());
        db.insertOrThrow("messages", null, message);

        ContentValues conversation = new ContentValues();
        conversation.put("updated_at", System.currentTimeMillis());
        if ("user".equals(role)) {
            try (Cursor cursor = db.rawQuery(
                    "SELECT COUNT(*) FROM messages WHERE conversation_id=?",
                    new String[]{Long.toString(conversationId)})) {
                if (cursor.moveToFirst() && cursor.getInt(0) == 1) {
                    conversation.put("title", titleFrom(content));
                }
            }
        }
        db.update("conversations", conversation, "id=?",
                new String[]{Long.toString(conversationId)});
    }

    private static String titleFrom(String content) {
        String title = content.trim().replaceAll("\\s+", " ");
        return title.length() <= 48 ? title : title.substring(0, 47) + "…";
    }
}
