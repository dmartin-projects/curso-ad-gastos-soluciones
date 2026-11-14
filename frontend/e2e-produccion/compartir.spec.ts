import { expect, test } from '@playwright/test';

/**
 * Módulo 81, ejercicio 1: compartir una foto con la PWA (share_target). El service worker solo existe en el
 * build de producción, así que va con los de e2e-produccion (playwright.produccion.config.ts, módulo 83).
 */
const DEMO = { email: 'demo@example.com', password: 'demo12345-demo' };

test('compartir una foto: el SW la guarda, la pantalla la ofrece y se sube una sola vez', async ({
  page,
  request,
}) => {
  await page.goto('/login');
  await page.getByLabel('Email').fill(DEMO.email);
  await page.getByLabel('Contraseña').fill(DEMO.password);
  await page.getByRole('button', { name: 'Entrar' }).click();
  await expect(page).not.toHaveURL(/login/);

  // registerWhenStable:30000: el SW tarda en registrarse. La primera vez no controla la página que lo registró
  // (hasta recargar): y sin control, el POST de compartir iría al servidor
  await page.evaluate(() => navigator.serviceWorker.ready.then(() => true));
  if (!(await page.evaluate(() => navigator.serviceWorker.controller !== null)))
    await page.reload();
  await expect
    .poll(() => page.evaluate(() => navigator.serviceWorker.controller?.scriptURL ?? ''), {
      timeout: 45_000,
    })
    .toMatch(/sw-gastos\.js$/);

  const manifest = await (await request.get('/manifest.webmanifest')).json();
  expect(manifest.share_target.action).toBe('/compartir');
  expect(manifest.share_target.params.files[0].name).toBe('ticket');

  // Lo que hace el sistema operativo al compartir: una navegación POST multipart a /compartir.
  // La foto se dibuja en un canvas: un JPEG de verdad, que el backend acepta
  await page.evaluate(async () => {
    const canvas = Object.assign(document.createElement('canvas'), { width: 60, height: 80 });
    const ctx = canvas.getContext('2d')!;
    ctx.fillStyle = '#eee';
    ctx.fillRect(0, 0, 60, 80);
    const blob = await new Promise<Blob>((r) => canvas.toBlob((b) => r(b!), 'image/jpeg'));
    const form = Object.assign(document.createElement('form'), {
      method: 'POST',
      action: '/compartir',
      enctype: 'multipart/form-data',
    });
    const input = Object.assign(document.createElement('input'), { type: 'file', name: 'ticket' });
    const dt = new DataTransfer();
    dt.items.add(new File([blob], 'foto galería.jpg', { type: 'image/jpeg' }));
    input.files = dt.files;
    form.append(input);
    document.body.append(form);
    form.submit();
  });

  await page.waitForURL('**/hogares/1/tickets', { timeout: 20_000 });
  const aviso = page.getByRole('status').filter({ hasText: 'Compartido' });
  await expect(aviso).toContainText('foto galería.jpg');
  const subida = page.waitForResponse(
    (r) => r.url().endsWith('/tickets/') && r.request().method() === 'POST',
  );
  await aviso.getByRole('button', { name: 'Subir' }).click();
  expect((await subida).status()).toBe(202);
  await expect(aviso).toHaveCount(0);

  // La caché del SW ya no lo tiene: volver a /compartir no lo sube otra vez
  await page.goto('/compartir');
  await expect(page.getByText('No ha llegado ningún archivo')).toBeVisible();
});
