import { expect, test } from "@playwright/test";

/**
 * Flujo completo con datos reales (NASA POWER, ERA5, SoilGrids, CONEAT): campo de ejemplo,
 * preferencias, rotación recomendada, plan propio arrastrando un cultivo, escenario seco y exportar.
 */
test("del campo de ejemplo al informe exportado", async ({ page }) => {
  await page.goto("/");
  await page.evaluate(() => sessionStorage.clear());
  await page.reload();

  // 1. Campo de ejemplo (3 potreros reales de Río Negro)
  await page.getByRole("button", { name: /campo de ejemplo/i }).click();
  await expect(page.locator(".plan-bar")).toBeVisible();

  // 2. Preferencias antes de recomendar: sin soja, sin riego
  const prefs = page.locator(".prefs-card");
  await expect(prefs).toBeVisible();
  await prefs.getByRole("button", { name: /Soja/ }).click();
  await prefs.getByRole("button", { name: "Generar rotaciones" }).click();
  await expect(prefs).toBeHidden();

  // 3. Llega la rotación recomendada, con puntaje, y ninguna temporada tiene soja
  const rotation = page.locator("#rbPlans select");
  await expect(rotation).toContainText(/Recomendada · \d+/);
  await expect(page.locator(".bar-seasons .season strong", { hasText: "Soja" })).toHaveCount(0);

  // 4. El porqué de una temporada, con los tres escenarios
  await page.locator(".bar-seasons .season").first().click();
  await expect(page.locator(".side-sheet .years")).toContainText(/Seco\s*\d+/);

  // 5. Plan propio: arrastrar el primer cultivo de la lista a la tercera temporada
  const crop = page.locator(".dock-list button").first();
  await expect(crop).toBeVisible();
  await crop.dragTo(page.locator(".bar-seasons .season").nth(2));
  await expect(rotation.locator("option:checked")).toHaveText(/Mi plan/);

  // 6. Escenario seco: cambia el puntaje del plan
  const normal = await page.locator("#rbYear select").evaluate(() => document.querySelector("#rbPlans select").selectedOptions[0].textContent);
  await page.locator("#rbYear select").selectOption("dry");
  await expect(rotation.locator("option:checked")).not.toHaveText(normal);

  // 7. Exportar PDF y Excel
  for (const [label, ext] of [["PDF", "pdf"], ["Excel", "xlsx"]]) {
    await page.locator(".export-menu summary").click();
    const download = page.waitForEvent("download");
    await page.locator(".export-pop button", { hasText: label }).click();
    expect((await download).suggestedFilename()).toMatch(new RegExp(`juxtacrop-plan-.*\.${ext}$`));
  }
});
