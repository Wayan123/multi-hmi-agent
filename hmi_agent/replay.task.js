// Haiwell cyclic script task: 100 ms. Internal Sim variables only.
// Start with Tick=0 (non-retained); one run per start of the simulation.
var tick = $Sim.Tick;
var lamp = 0;
if (tick >= 0 && tick < 511 && Math.floor(tick) == tick) {
  if (tick > 0) {
    var phase = Math.floor((tick - 1) / 10) % 10;
    lamp = phase <= 5 ? phase + 1 : 11 - phase;
  }
  $Sim.Tick = tick + 1;
  $Sim.Done = 0;
} else {
  $Sim.Tick = 511;
  $Sim.Done = 1;
}
$Sim.Lamp01 = lamp == 1 ? 1 : 0;
$Sim.Lamp02 = lamp == 2 ? 1 : 0;
$Sim.Lamp03 = lamp == 3 ? 1 : 0;
$Sim.Lamp04 = lamp == 4 ? 1 : 0;
$Sim.Lamp05 = lamp == 5 ? 1 : 0;
$Sim.Lamp06 = lamp == 6 ? 1 : 0;
