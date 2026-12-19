package ru.nexus.studio;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.graphics.Color;
import android.os.Build;
import android.os.Bundle;
import android.util.AtomicFile;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ListView;
import android.widget.ScrollView;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import org.json.JSONTokener;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileNotFoundException;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

public class MainActivity extends Activity {
    private static final int IMPORT_REQUEST = 42;
    private static final int MAX_IMPORT_BYTES = 800000;
    private static final String ACTIVE_CONVERSATION = "active_conversation";

    private final NativeModel model = new NativeModel();
    private EditText input;
    private TextView status;
    private TextView output;
    private Button train;
    private Button ask;
    private Button importFile;
    private Button clear;
    private AtomicFile weights;
    private ConversationStore conversations;
    private long conversationId;
    private boolean busy;
    private String startupMessage;

    @Override
    public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        weights = new AtomicFile(new File(getFilesDir(), "native_v2.weights"));
        try (InputStream stream = weights.openRead()) {
            model.load(stream);
        } catch (FileNotFoundException ignored) {
        } catch (Exception exception) {
            statusText("Сохраненные веса повреждены; начато с новой модели.");
        }

        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setStatusBarColor(0xff101722);
            getWindow().setNavigationBarColor(0xff101722);
            getWindow().getDecorView().setFitsSystemWindows(true);
        }

        int padding = dp(16);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(padding, dp(20), padding, padding);
        root.setBackgroundColor(0xff101722);

        TextView title = new TextView(this);
        title.setText("JARVIS AI • Mobile");
        title.setTextColor(Color.WHITE);
        title.setTextSize(22);
        title.setPadding(0, 0, 0, dp(8));
        root.addView(title);

        status = new TextView(this);
        status.setTextColor(0xffa8bed8);
        status.setTextSize(13);
        status.setPadding(0, 0, 0, dp(10));
        root.addView(status);

        input = new EditText(this);
        input.setHint("Запрос или учебный текст");
        input.setHintTextColor(0xff8897a8);
        input.setTextColor(Color.WHITE);
        input.setMinLines(3);
        input.setMaxLines(7);
        input.setBackgroundColor(0xff1b2636);
        input.setPadding(dp(12), dp(10), dp(12), dp(10));
        root.addView(input);

        LinearLayout conversationActions = new LinearLayout(this);
        conversationActions.setOrientation(LinearLayout.HORIZONTAL);
        conversationActions.setPadding(0, dp(10), 0, 0);
        Button newConversation = outlinedButton("Новый диалог", 0xff2878ff);
        Button history = outlinedButton("История и поиск", 0xff475b73);
        conversationActions.addView(newConversation);
        conversationActions.addView(history);
        root.addView(conversationActions);

        LinearLayout actions = new LinearLayout(this);
        actions.setOrientation(LinearLayout.HORIZONTAL);
        actions.setPadding(0, dp(10), 0, dp(10));
        ask = outlinedButton("Ответ", 0xff2878ff);
        train = outlinedButton("Обучить", 0xff2aa876);
        importFile = outlinedButton("Импорт", 0xffd09a46);
        clear = outlinedButton("Очистить ввод", 0xff8796a6);
        actions.addView(ask);
        actions.addView(train);
        actions.addView(importFile);
        actions.addView(clear);
        root.addView(actions);

        TextView responseLabel = new TextView(this);
        responseLabel.setText("Ответ");
        responseLabel.setTextColor(0xffa8bed8);
        responseLabel.setPadding(0, 0, 0, dp(6));
        root.addView(responseLabel);

        output = new TextView(this);
        output.setText("Локальная экспериментальная модель готова к загрузке учебного текста.");
        output.setTextIsSelectable(true);
        output.setTextColor(0xffedf3f8);
        output.setTextSize(16);
        output.setPadding(dp(12), dp(12), dp(12), dp(12));
        output.setBackgroundColor(0xff1b2636);
        if (startupMessage != null) output.setText(startupMessage);

        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.addView(output, new ScrollView.LayoutParams(
                ScrollView.LayoutParams.MATCH_PARENT,
                ScrollView.LayoutParams.WRAP_CONTENT));
        root.addView(scroll, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, 0, 1));

        setContentView(root);
        conversations = new ConversationStore(this);
        long savedConversation = getPreferences(MODE_PRIVATE).getLong(ACTIVE_CONVERSATION, -1);
        conversationId = conversations.containsConversation(savedConversation)
                ? savedConversation : conversations.createConversation();
        getPreferences(MODE_PRIVATE).edit().putLong(ACTIVE_CONVERSATION, conversationId).apply();
        refresh();
        renderConversation();

        newConversation.setOnClickListener(view -> startConversation());
        history.setOnClickListener(view -> showHistory());

        ask.setOnClickListener(view -> {
            String prompt = input.getText().toString();
            if (prompt.trim().isEmpty()) {
                output.setText("Введите запрос.");
                return;
            }
            if (prompt.length() > 10000) {
                output.setText("Лимит сообщения — 10 000 символов.");
                return;
            }
            String reply = model.steps == 0
                    ? "Сначала импортируйте или введите учебный текст."
                    : "Экспериментальный ответ:\n" + model.generate(prompt, 180);
            try {
                conversations.addExchange(conversationId, prompt, reply);
                renderConversation();
            } catch (RuntimeException exception) {
                output.setText("Не удалось сохранить диалог: " + exception.getMessage());
            }
        });
        train.setOnClickListener(view -> learn(input.getText().toString()));
        importFile.setOnClickListener(view -> {
            Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
            intent.setType("*/*");
            intent.addCategory(Intent.CATEGORY_OPENABLE);
            startActivityForResult(intent, IMPORT_REQUEST);
        });
        clear.setOnClickListener(view -> {
            input.setText("");
            renderConversation();
        });
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private Button outlinedButton(String text, int color) {
        Button button = new Button(this);
        button.setText(text);
        button.setTextColor(Color.WHITE);
        button.setTextSize(12);
        button.setBackgroundColor(color);
        LinearLayout.LayoutParams layout = new LinearLayout.LayoutParams(0, dp(48), 1);
        layout.setMargins(dp(3), 0, dp(3), 0);
        button.setLayoutParams(layout);
        return button;
    }

    private void statusText(String text) {
        runOnUiThread(() -> {
            if (output == null) startupMessage = text;
            else output.setText(text);
        });
    }

    private void startConversation() {
        conversationId = conversations.createConversation();
        getPreferences(MODE_PRIVATE).edit().putLong(ACTIVE_CONVERSATION, conversationId).apply();
        renderConversation();
    }

    private void renderConversation() {
        if (output == null || conversations == null) return;
        List<ConversationStore.Message> messages = conversations.messages(conversationId);
        if (messages.isEmpty()) {
            output.setText(startupMessage != null
                    ? startupMessage : "Новый диалог. Экспериментальная локальная модель готова.");
            return;
        }
        StringBuilder text = new StringBuilder();
        int first = Math.max(0, messages.size() - 40);
        if (first > 0) text.append("Показаны последние сообщения.\n\n");
        for (int i = first; i < messages.size(); i++) {
            ConversationStore.Message message = messages.get(i);
            text.append("assistant".equals(message.role) ? "JARVIS" : "Вы").append(":\n")
                    .append(message.content).append("\n\n");
        }
        output.setText(text.toString().trim());
    }

    private void showHistory() {
        LinearLayout content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        EditText search = new EditText(this);
        search.setSingleLine(true);
        search.setHint("Поиск по названию и сообщениям");
        content.addView(search);
        ListView list = new ListView(this);
        content.addView(list, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, dp(320)));

        List<ConversationStore.Conversation> entries = new ArrayList<>();
        ArrayAdapter<String> adapter = new ArrayAdapter<>(
                this, android.R.layout.simple_list_item_1, new ArrayList<>());
        list.setAdapter(adapter);
        Runnable refreshList = () -> {
            entries.clear();
            entries.addAll(conversations.searchConversations(search.getText().toString()));
            adapter.clear();
            for (ConversationStore.Conversation entry : entries) adapter.add(entry.title);
            adapter.notifyDataSetChanged();
        };
        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle("Диалоги")
                .setView(content)
                .setNegativeButton("Закрыть", null)
                .create();
        search.addTextChangedListener(new TextWatcher() {
            @Override
            public void beforeTextChanged(CharSequence value, int start, int count, int after) {}
            @Override
            public void onTextChanged(CharSequence value, int start, int before, int count) {
                refreshList.run();
            }
            @Override
            public void afterTextChanged(Editable value) {}
        });
        list.setOnItemClickListener((parent, view, position, id) -> {
            conversationId = entries.get(position).id;
            getPreferences(MODE_PRIVATE).edit().putLong(ACTIVE_CONVERSATION, conversationId).apply();
            renderConversation();
            dialog.dismiss();
        });
        list.setOnItemLongClickListener((parent, view, position, id) -> {
            ConversationStore.Conversation selected = entries.get(position);
            new AlertDialog.Builder(this)
                    .setTitle(selected.title)
                    .setItems(new String[]{"Переименовать", "Удалить"}, (menu, action) -> {
                        if (action == 0) renameConversation(selected, refreshList);
                        else confirmDeleteConversation(selected, refreshList);
                    })
                    .show();
            return true;
        });
        refreshList.run();
        dialog.show();
    }

    private void renameConversation(ConversationStore.Conversation selected, Runnable refreshList) {
        EditText title = new EditText(this);
        title.setSingleLine(true);
        title.setText(selected.title);
        new AlertDialog.Builder(this)
                .setTitle("Переименовать диалог")
                .setView(title)
                .setNegativeButton("Отмена", null)
                .setPositiveButton("Сохранить", (dialog, which) -> {
                    try {
                        conversations.renameConversation(selected.id, title.getText().toString());
                    } catch (RuntimeException exception) {
                        output.setText("Не удалось переименовать диалог: " + exception.getMessage());
                    }
                    refreshList.run();
                })
                .show();
    }

    private void confirmDeleteConversation(ConversationStore.Conversation selected, Runnable refreshList) {
        new AlertDialog.Builder(this)
                .setTitle("Удалить диалог?")
                .setMessage("История этого диалога будет удалена с устройства.")
                .setNegativeButton("Отмена", null)
                .setPositiveButton("Удалить", (dialog, which) -> {
                    try {
                        conversations.deleteConversation(selected.id);
                        if (conversationId == selected.id) startConversation();
                        else renderConversation();
                    } catch (RuntimeException exception) {
                        output.setText("Не удалось удалить диалог: " + exception.getMessage());
                    }
                    refreshList.run();
                })
                .show();
    }

    private void refresh() {
        if (status == null) return;
        status.setText("Локальная модель • шагов SGD: " + model.steps);
        ask.setEnabled(!busy);
        train.setEnabled(!busy);
        importFile.setEnabled(!busy);
        clear.setEnabled(!busy);
    }

    private void learn(String text) {
        if (busy || text.trim().isEmpty()) return;
        if (text.length() > 10000) {
            output.setText("Лимит 10 000 символов за одну загрузку.");
            return;
        }
        busy = true;
        refresh();
        output.setText("Обучение на телефоне...");
        new Thread(() -> {
            String result;
            FileOutputStream stream = null;
            try {
                model.train(text);
                stream = weights.startWrite();
                model.save(stream);
                weights.finishWrite(stream);
                result = "Веса обновлены и сохранены на Huawei.";
            } catch (Exception exception) {
                if (stream != null) weights.failWrite(stream);
                result = "Ошибка обучения: " + exception.getMessage();
            }
            String resultMessage = result;
            runOnUiThread(() -> {
                busy = false;
                refresh();
                output.setText(resultMessage);
            });
        }).start();
    }

    private static void collect(Object value, StringBuilder builder) throws JSONException {
        if (value instanceof JSONArray) {
            JSONArray array = (JSONArray) value;
            for (int i = 0; i < array.length(); i++) collect(array.get(i), builder);
        } else if (value instanceof JSONObject) {
            JSONObject object = (JSONObject) value;
            for (String key : new String[]{
                    "question", "prompt", "instruction", "input", "answer",
                    "response", "output", "content", "text", "messages"}) {
                if (object.has(key)) collect(object.get(key), builder);
            }
        } else if (value instanceof String) {
            builder.append((String) value).append('\n');
        }
    }

    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request != IMPORT_REQUEST || result != RESULT_OK || data == null || data.getData() == null) return;
        try (InputStream stream = getContentResolver().openInputStream(data.getData())) {
            if (stream == null) throw new IOException("Файл недоступен");
            ByteArrayOutputStream buffer = new ByteArrayOutputStream();
            byte[] chunk = new byte[8192];
            int read;
            while ((read = stream.read(chunk)) != -1) {
                if (buffer.size() + read > MAX_IMPORT_BYTES) throw new IOException("Файл больше 800 КБ");
                buffer.write(chunk, 0, read);
            }
            String text = new String(buffer.toByteArray(), StandardCharsets.UTF_8).trim();
            if (text.startsWith("{") || text.startsWith("[")) {
                StringBuilder extracted = new StringBuilder();
                try {
                    collect(new JSONTokener(text).nextValue(), extracted);
                } catch (JSONException exception) {
                    extracted.setLength(0);
                    for (String line : text.split("\\r?\\n")) {
                        if (!line.trim().isEmpty()) {
                            collect(new JSONTokener(line).nextValue(), extracted);
                        }
                    }
                }
                text = extracted.toString();
            }
            if (text.length() > 10000) text = text.substring(0, 10000);
            input.setText(text);
            output.setText("Материал загружен. Проверьте текст и нажмите «Обучить».");
        } catch (Exception exception) {
            output.setText("Ошибка импорта: " + exception.getMessage());
        }
    }

    @Override
    protected void onDestroy() {
        if (conversations != null) conversations.close();
        super.onDestroy();
    }
}
