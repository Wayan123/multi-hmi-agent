// Haiwell_Conveyor_Test — cyclic task, run every 100 ms.
// SIMULATION ONLY: no PLC, no machine. EStopActive is a simulated status,
// not a safety function.
//
// Variable group: Conveyor (internal variables, initial values in tags.csv).
// State: 0 Idle, 1 Prestart, 2 Running, 3 Complete, 4 EStop.
// Commands (StartCmd, StopCmd, ResetCmd, ProductPulse) are consumed every scan
// so a held button acts once. The cycle time and the 3000 ms prestart below
// must match the task period configured in the editor.
var cycleMs = 100;
var prestartMs = 3000;

var start = $Conveyor.StartCmd == 1;
var stop = $Conveyor.StopCmd == 1;
var reset = $Conveyor.ResetCmd == 1;
var product = $Conveyor.ProductPulse == 1;
$Conveyor.StartCmd = 0;
$Conveyor.StopCmd = 0;
$Conveyor.ResetCmd = 0;
$Conveyor.ProductPulse = 0;

// Precedence: E-stop, then Stop, then Reset / Start / Product.
if ($Conveyor.EStopActive == 1) {
  $Conveyor.State = 4;
  $Conveyor.PrestartElapsed = 0;
} else if ($Conveyor.State === 4) {
  // Release returns to Idle and never restarts on its own.
  $Conveyor.State = 0;
} else if (stop) {
  $Conveyor.State = 0;
  $Conveyor.PrestartElapsed = 0;
} else if ($Conveyor.State === 0) {
  if (reset) {
    $Conveyor.ProductCount = 0;
    $Conveyor.PrestartElapsed = 0;
  } else if (start && $Conveyor.ProductCount < $Conveyor.TargetAccepted) {
    $Conveyor.State = 1;
    $Conveyor.PrestartElapsed = 0;
  }
} else if ($Conveyor.State === 1) {
  $Conveyor.PrestartElapsed = $Conveyor.PrestartElapsed + cycleMs;
  if ($Conveyor.PrestartElapsed >= prestartMs) {
    $Conveyor.State = 2;
    $Conveyor.PrestartElapsed = 0;
  }
} else if ($Conveyor.State === 2) {
  if (product) {
    $Conveyor.ProductCount = $Conveyor.ProductCount + 1;
    if ($Conveyor.ProductCount >= $Conveyor.TargetAccepted) {
      $Conveyor.State = 3;
    }
  }
} else if ($Conveyor.State === 3) {
  if (reset) {
    $Conveyor.ProductCount = 0;
    $Conveyor.State = 0;
  }
}

// Batch target: accepted only in Idle, integer 1-1000; otherwise the entry
// field is reverted to the accepted value.
if ($Conveyor.State === 0) {
  var target = $Conveyor.BatchTarget;
  if (target >= 1 && target <= 1000 && Math.floor(target) == target) {
    $Conveyor.TargetAccepted = target;
  } else {
    $Conveyor.BatchTarget = $Conveyor.TargetAccepted;
  }
  $Conveyor.InputLock = 0;
} else {
  $Conveyor.BatchTarget = $Conveyor.TargetAccepted;
  $Conveyor.InputLock = 1;
}

// Outputs follow the state only.
$Conveyor.HornOn = $Conveyor.State === 1 ? 1 : 0;
$Conveyor.MotorOn = $Conveyor.State === 2 ? 1 : 0;
