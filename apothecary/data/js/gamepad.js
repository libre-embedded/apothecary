console.log("test");

window.addEventListener("gamepadconnected", (e) => {
  console.log(
    "(%s) Gamepad connected at index %d: %s. %d buttons, %d axes.",
    tab.name,
    e.gamepad.index,
    e.gamepad.id,
    e.gamepad.buttons.length,
    e.gamepad.axes.length,
  );
});

window.addEventListener("gamepaddisconnected", (e) => {
  console.log(
    "(%s) Gamepad disconnected from index %d: %s",
    tab.name,
    e.gamepad.index,
    e.gamepad.id,
  );
});
