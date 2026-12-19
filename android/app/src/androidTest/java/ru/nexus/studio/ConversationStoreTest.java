package ru.nexus.studio;

import android.content.Context;
import android.test.InstrumentationTestCase;

import java.util.List;

public final class ConversationStoreTest extends InstrumentationTestCase {
    private ConversationStore store;

    @Override
    protected void setUp() throws Exception {
        super.setUp();
        Context context = getInstrumentation().getTargetContext();
        context.deleteDatabase("jarvis_conversations.db");
        store = new ConversationStore(context);
    }

    @Override
    protected void tearDown() throws Exception {
        if (store != null) store.close();
        getInstrumentation().getTargetContext().deleteDatabase("jarvis_conversations.db");
        super.tearDown();
    }

    public void testExchangeSearchRenameAndDelete() {
        long id = store.createConversation();
        store.addExchange(id, "Погода в Москве", "Локальный ответ");
        store.close();
        store = new ConversationStore(getInstrumentation().getTargetContext());

        List<ConversationStore.Message> messages = store.messages(id);
        assertEquals(2, messages.size());
        assertEquals("user", messages.get(0).role);
        assertEquals("assistant", messages.get(1).role);
        assertEquals(1, store.searchConversations("Москве").size());

        store.renameConversation(id, "Погода");
        assertEquals("Погода", store.searchConversations("Погода").get(0).title);
        store.deleteConversation(id);
        assertFalse(store.containsConversation(id));
        assertTrue(store.messages(id).isEmpty());
    }

    public void testExchangeRejectsInvalidInputAtomically() {
        long id = store.createConversation();
        try {
            store.addExchange(id, "Запрос", "");
            fail("Пустой ответ должен быть отклонён.");
        } catch (IllegalArgumentException expected) {
            assertTrue(store.messages(id).isEmpty());
        }
    }
}
