# Protocolab

App de aprendizaje de seguridad estilo Duolingo: criptografía, PKI, TLS, KMS/HSM, identidad, OAuth/JWT, IAM/PAM, WAF, Zero Trust, redes cloud, DevSecOps, detección, APIs y PQC.

## Descargar el APK

Cada push a `protocolab/` compila el APK con GitHub Actions y lo publica en la release **protocolab-latest** de este repositorio (archivo `Protocolab.apk`).

## Estructura

- `www/`: la app web (index.html, cadena.html y fuentes locales). Funciona sin internet.
- `android/`: proyecto Android generado con Capacitor 7.
- `assets/icon.svg`: ícono fuente.

## Compilar localmente

```
npm ci
npx cap sync android
cd android && ./gradlew assembleDebug
```

El APK queda en `android/app/build/outputs/apk/debug/app-debug.apk`. Requiere JDK 21 y Android SDK 35.
