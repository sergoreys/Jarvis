package ru.nexus.studio;

import android.content.Context;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;

import java.util.List;

import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

@RunWith(AndroidJUnit4.class)
public final class ConversationStoreTest {
    private ConversationStore store;

    @Before
    public void setUp() {
        Context context = InstrumentationRegistry.getInstrumentation().getTargetContext();
        context.deleteDatabase("jarvis_conversations.db");
        store = new ConversationStore(context);
    }

    @After
    public void tearDown() {
        if (store != null) store.close();
        InstrumentationRegistry.getInstrumentation().getTargetContext()
                .deleteDatabase("jarvis_conversations.db");
    }

    @Test
    public void testExchangeSearchRenameAndDelete() {
        long id = store.createConversation();
        store.addExchange(id, "Погода в Москве", "Локальный ответ");
        store.close();
        store = new ConversationStore(InstrumentationRegistry.getInstrumentation().getTargetContext());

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

    @Test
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
