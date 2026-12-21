// Buttons that send commands to the server.
//
//   <button data-command="lights">           one tap
//   <button data-command="horn" data-hold>   held for as long as the finger stays on it
//
// Whether a function is on comes from the game, through data-lamp, not from the tap.

const FAILED_FOR = 1500; // ms that a button stays marked when the game did not take a command

/** Connects the panel's buttons to send(); returns the function that shows a reply. */
export function bindControls(panel, send) {
  const buttons = [...panel.querySelectorAll("[data-command]")];

  for (const button of buttons) {
    const { command } = button.dataset;
    const tap = () => navigator.vibrate?.(15);

    if (!("hold" in button.dataset)) {
      button.addEventListener("click", () => {
        tap();
        send({ command, action: "press" });
      });
      continue;
    }

    let held = false;
    const release = () => {
      if (!held) return;
      held = false;
      button.classList.remove("pressed");
      send({ command, action: "release" });
    };
    button.addEventListener("pointerdown", event => {
      if (held) return;
      held = true;
      button.setPointerCapture(event.pointerId); // so the release arrives even off the button
      button.classList.add("pressed");
      tap();
      send({ command, action: "hold" });
    });
    for (const type of ["pointerup", "pointercancel", "lostpointercapture"]) button.addEventListener(type, release);
    document.addEventListener("visibilitychange", release);
    button.addEventListener("contextmenu", event => event.preventDefault()); // long press on Android
  }

  return result => {
    if (result.ok) return;
    for (const button of buttons) {
      if (button.dataset.command !== result.command) continue;
      button.classList.add("failed");
      setTimeout(() => button.classList.remove("failed"), FAILED_FOR);
    }
  };
}
