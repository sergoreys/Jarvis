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
