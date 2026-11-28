import { expect, test, type Browser, type Page } from "@playwright/test";

const API = process.env.E2E_API_URL ?? "http://localhost:8100/api";
const TEAM = "team_ops"; // Harper (u8) facilitates, Indy (u9) joins.
// Set E2E_DEMO_FAILURE=1 to produce a failing run with a trace artifact.
const DEMO_FAILURE = process.env.E2E_DEMO_FAILURE === "1";

async function token(email: string): Promise<string> {
  const res = await fetch(`${API}/auth/login`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ email }) });
  return (await res.json()).token;
}

/** Leave the team without an active meeting so the test can be re-run. */
async function endLeftoverMeeting() {
  for (const email of ["harper@acme.test", "indy@acme.test", "avery@acme.test"]) {
    const t = await token(email);
    const headers = { authorization: `Bearer ${t}` };
    const active = await (await fetch(`${API}/teams/${TEAM}/meetings/active`, { headers })).json();
    if (!active) return;
    await fetch(`${API}/teams/${TEAM}/meetings/${active.id}/end`, { method: "POST", headers });
  }
}

async function signedInPage(browser: Browser, userId: string): Promise<Page> {
  // Separate browser contexts = two independent browsers.
  const context = await browser.newContext();
  const page = await context.newPage();
  await page.goto("/login");
  await page.getByTestId(`login-${userId}`).click();
  await expect(page.getByTestId("team-name")).toBeVisible();
  await page.goto(`/teams/${TEAM}`);
  await expect(page.getByTestId("team-name")).toHaveText("Operations");
  return page;
}

test("facilitator advances the agenda and the second browser follows", async ({ browser }) => {
  await endLeftoverMeeting();
  const facilitator = await signedInPage(browser, "u8");
  const teammate = await signedInPage(browser, "u9");

  // Facilitator starts the meeting.
  await facilitator.getByTestId("start-meeting").click();
  const section = (p: Page) => p.getByTestId("meeting-section");
  await expect(section(facilitator)).toHaveAttribute("data-section", "scorecard");

  // Teammate sees it live on the team page and joins.
  await teammate.getByTestId("join-meeting").click();
  await expect(section(teammate)).toHaveAttribute("data-section", "scorecard");
  await expect(facilitator.getByTestId("attendees")).toContainText("Indy Ito");
  await expect(teammate.getByTestId("advance-meeting")).toHaveCount(0); // not the facilitator

  // Both browsers show the same server-owned timer.
  await expect(teammate.getByTestId("section-timer")).toContainText(/0[45]:\d\d/);

  // Advance: the second browser follows within about a second.
  await facilitator.getByTestId("advance-meeting").click();
  await expect(section(teammate)).toHaveAttribute("data-section", DEMO_FAILURE ? "conclude" : "ids", { timeout: 1_500 });
  await expect(teammate.getByTestId("section-timer")).toContainText(/(59|60):\d\d/);

  await facilitator.getByTestId("advance-meeting").click();
  await expect(section(teammate)).toHaveAttribute("data-section", "conclude", { timeout: 1_500 });

  // A refresh recovers the current state.
  await teammate.reload();
  await expect(section(teammate)).toHaveAttribute("data-section", "conclude");

  // Both rate; the average is shared.
  await teammate.getByTestId("rate-8").click();
  await facilitator.getByTestId("rate-9").click();
  await expect(teammate.getByTestId("average-rating")).toHaveText("8.5");

  // End: everyone lands on the summary.
  await facilitator.getByTestId("end-meeting").click();
  await expect(teammate.getByTestId("meeting-summary")).toBeVisible({ timeout: 2_000 });
  await expect(teammate.getByTestId("summary-rating")).toHaveText("8.5");
  await expect(facilitator.getByTestId("meeting-summary")).toBeVisible();
});
