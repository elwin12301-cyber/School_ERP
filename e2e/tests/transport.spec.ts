import type { Page } from "@playwright/test";

import { addStudents, checkScreen, expect, go, must, openLetter, readySchool, signIn, site, staffPage, test, writeNotice, day } from "./support";

const press = (page: Page, name: string | RegExp) =>
  page.getByRole("button", { name, exact: typeof name === "string" }).first().click();
const say = (page: Page, text: string | RegExp) => expect(page.getByText(text).first()).toBeVisible();

/** checkScreen stretches the page, so it is loaded again afterwards. */
async function check(page: Page, name: string) {
  await checkScreen(page, name);
  await page.reload();
}

test("a vehicle, a route, a student, a trip and what the family sees", async ({ page, customer }) => {
  test.setTimeout(300_000);
  await signIn(page, customer.slug, customer.admin);
  const ready = await readySchool(page);
  const [anu] = await addStudents(page, ready.section, ["Anu Rao", "Bala Iyer"]);
  await writeNotice(page, ready.school.id);
  const family = await openLetter(page, customer.slug, ready.school.id, anu!.id);
  const helper = await staffPage(page, customer.slug, "Teacher");
  const at = (path: string) => site(customer.slug) + path;
  const dialog = page.getByRole("dialog");

  await test.step("transport is turned on with its fee head", async () => {
    const url = `/schools/${ready.school.id}`;
    await must(page, "POST", `${url}/fee-heads`, { name: "Transport", applies_to: "optional" });
    await must(page, "PUT", `/academic-years/${ready.year.id}/fee-plan/instalments`, {
      version: 0, instalments: [{ name: "Term 1", due_on: day(20) }, { name: "Term 2", due_on: day(80) }],
    });
    await page.goto(at("/transport/setup"));
    await page.getByText("This school uses transport").click();
    await page.getByLabel("Fee head for transport").selectOption({ label: "Transport" });
    await press(page, "Save");
    await say(page, "Charges that do not match");
    await check(page, "transport setup");
  });

  await test.step("a vehicle and a driver", async () => {
    await page.goto(at("/transport"));
    await press(page, "Add a vehicle");
    await dialog.getByRole("textbox", { name: "Registration number" }).fill("TN 01 AB 1234");
    await dialog.getByLabel("Seats").fill("30");
    await dialog.getByRole("button", { name: "Save" }).click();
    await say(page, "TN 01 AB 1234, 30 seats");
    await press(page, "Add a driver or attendant");
    await dialog.getByRole("textbox", { name: "Full name" }).fill("Murugan");
    await dialog.getByRole("button", { name: "Save" }).click();
    await say(page, "Murugan, Driver");
    await check(page, "vehicles and crew");
  });

  await test.step("a route with stops, their amounts and a student", async () => {
    await page.goto(at("/transport/routes"));
    await press(page, "Add a route");
    await dialog.getByRole("textbox", { name: "Route name" }).fill("North");
    await dialog.getByLabel("Vehicle").selectOption({ label: "TN 01 AB 1234" });
    await dialog.getByLabel("Driver").selectOption({ label: "Murugan" });
    await dialog.getByRole("button", { name: "Save" }).click();
    await press(page, "Stops of North");
    await dialog.getByRole("button", { name: "Add a stop" }).click();
    await dialog.getByRole("textbox", { name: "Name of stop 1" }).fill("Anna Nagar");
    await dialog.getByLabel("Morning time of stop 1").fill("07:30");
    await dialog.getByRole("button", { name: "Save the stops" }).click();
    await say(page, /Anna Nagar \(morning 07:30/);

    await page.goto(at("/transport/setup"));
    await page.getByRole("textbox", { name: "North: Anna Nagar" }).fill("500");
    await press(page, "Save the amounts");
    await say(page, "Saved.");

    await page.goto(at("/transport/routes"));
    await press(page, "Add a student to North");
    await dialog.getByRole("searchbox", { name: "Student name or number" }).fill("Anu");
    await dialog.getByRole("button", { name: "Search" }).click();
    await dialog.getByRole("button", { name: "Add to the route" }).click();
    await say(page, "2 fee instalments charged.");
    await say(page, /Anu Rao: gets on at Anna Nagar/);
    await check(page, "bus routes");
  });

  await test.step("the attendant marks today's trip on a phone", async () => {
    const [school] = await must(page, "GET", "/schools");
    const crew = await must(page, "POST", `/transport/schools/${school.id}/crew`, {
      campus_id: ready.section.campus_id, kind: "attendant", staff_id: null, full_name: "Latha", user_id: helper.id,
      licence_number: null, status: "active",
    });
    const { items: [route] } = await must(page, "GET", `/transport/schools/${school.id}/routes`);
    await must(page, "PUT", `/transport/routes/${route.id}`, {
      campus_id: route.campus_id, name: route.name, vehicle_id: route.vehicle_id, driver_id: route.driver_id,
      attendant_id: crew.id, status: "active", version: route.version,
    });
    const phone = helper.page;
    await phone.setViewportSize({ width: 390, height: 844 });
    await phone.goto(at("/"));
    await go(phone, "Transport today");
    await press(phone, "Open North, Morning");
    await phone.getByRole("group", { name: "Anu Rao" }).getByRole("button", { name: "Got on" }).click();
    await say(phone, /Got on, by/);
    await checkScreen(phone, "mark a trip");
    await phone.reload();
    await press(phone, "Open North, Morning");
    await press(phone, "Close the trip");
    await say(phone, "This trip is closed. The office can correct it.");
  });

  await test.step("the family sees their own child", async () => {
    await family.goto(at(`/family/${anu!.id}/transport`));
    await say(family, "TN 01 AB 1234");
    await say(family, /Morning: Got on/);
    await expect(family.getByText("Bala")).toHaveCount(0);
    await check(family, "child transport");
  });
});
