# JARVIS AI для Android

Минимальная версия Android: 8.0 (API 26).
Тестируемая цель: Huawei Pura 70 / EMUI 14.0+ / Android-совместимая среда.
Приложение использует только локальные данные и не требует аккаунта Huawei или Google Play Services.

## Сборка

Требуются JDK 17 и Android SDK platform 35.

```sh
export JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
export ANDROID_HOME=/путь/к/Android/Sdk
cd android
gradle -p . :app:assembleDebug
gradle -p . :app:assembleRelease
```

Готовые APK находятся в `app/build/outputs/apk/debug/` и `app/build/outputs/apk/release/`.

Для установки на Huawei включите «Установка приложений из этого источника» для проводника или выбранного менеджера APK.

## Установка APK из GitHub Actions

Откройте Actions → Build Android APK → последний успешный запуск → Artifacts → `JARVIS-AI-Android`. Скачайте архив и установите `app-debug.apk`. Это debug-сборка, подписанная временным ключом GitHub Actions, а не релиз с постоянным ключом. APK с другим ключом Android не установит поверх уже установленного приложения; не удаляйте старую версию, если важны её данные.

## Текущее состояние Android

Android сохраняет диалоги локально: можно создавать, искать, открывать, переименовывать и удалять историю. Данные находятся в приватном каталоге приложения, но отдельное шифрование базы пока не реализовано. Сборка пока остаётся экспериментальным прототипом: её небольшая локальная модель не эквивалентна Windows-версии; автономный LLM-runtime, голос, документы и остальные модули ещё не перенесены.

GitHub Actions собирает debug APK и APK instrumentation-тестов. Запуск Android-тестов требует реального устройства или emulator с аппаратной виртуализацией; текущий runner не предоставляет её, поэтому тесты нужно прогнать на Huawei Pura 70.
