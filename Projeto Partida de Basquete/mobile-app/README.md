# App nativo (Android/iOS)

O app é o mesmo PWA de `src/web/mobile`, empacotado com [Capacitor](https://capacitorjs.com).

```bash
cd mobile-app
npm install
npx cap add android            # uma vez (e/ou: npx cap add ios — precisa de macOS + Xcode)
FANTASY_API=https://seu-servidor.com npm run android
```

- `FANTASY_API` é a URL pública do backend (ver `docs/FANTASY.md`). O servidor precisa liberar CORS para o app: `CORS_ORIGINS=https://localhost,capacitor://localhost`.
- Para publicar: gere o AAB no Android Studio (Build → Generate Signed Bundle) e envie ao Google Play Console; no iOS, Archive no Xcode e envie ao App Store Connect. As duas lojas exigem conta de desenvolvedor.
- Notificações push dentro do app nativo usam FCM/APNs (plugin `@capacitor/push-notifications`); o Web Push do PWA funciona no navegador e no app instalado pela tela inicial.
