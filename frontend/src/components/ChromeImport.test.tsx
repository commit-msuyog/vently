import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { ChromeImport } from "./ChromeImport";

it.each([true, false])("requires confirmation for the displayed job and origin (%s)", async accepted => {
  const confirm = vi.spyOn(window, "confirm").mockReturnValue(accepted);
  const onImport = vi.fn();
  const result = { capture_id: "sample", origin: "https://jobs.example.org", fields: [{tag: "input"}] };
  try {
    render(<ChromeImport job="Intern at Acme" disabled={false} onImport={onImport} />);
    await userEvent.click(screen.getByRole("button", { name: "Import from Chrome" }));
    window.dispatchEvent(new MessageEvent("message", {
      source: window, origin: location.origin, data: { action: "vently-capture", result }
    }));
    await waitFor(() => expect(confirm).toHaveBeenCalledWith(
      expect.stringContaining("https://jobs.example.org the correct site for Intern at Acme")));
    expect(onImport).toHaveBeenCalledTimes(accepted ? 1 : 0);
    if (accepted) expect(onImport).toHaveBeenCalledWith(result);
  } finally {
    confirm.mockRestore();
  }
});
