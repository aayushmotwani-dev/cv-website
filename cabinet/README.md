# The control cabinet

A star-delta motor starter that runs in the browser, with a cabinet modelled in Blender. It is a simulation: no real PLC and no real motor are connected.

The step sequence comes from an exercise in my Bachelor's ([original program](../img/sps-stern-dreieck.webp), PC Worx). I kept the step names and added:

- the star contactor closes before the motor gets voltage, and the program checks that it has closed and opened
- a pause of 50 ms between star and delta
- stop, emergency stop and overload work in every step

Interlocks, emergency stop and overload relay also act on the contactor coils directly, as they would in a real cabinet. The tests switch this wiring off, because it would hide mistakes in the program. On the page you can switch it off too and cause a short circuit.

| File | What it does |
|---|---|
| `logic.js` | controller, contactors, motor and the tests, without any graphics |
| `view.js` | draws the model with three.js and connects the buttons |
| `model.py` | builds the whole model in Blender, in millimetres |
| `textures.py` | makes the surfaces (powder coat, cast metal, zinc, birch) and prints all labels on one sheet |
| `test.mjs` | runs the tests, then breaks the program in five ways and checks that the tests notice |
| `trace.mjs` | writes the numbers the Unity test compares itself with |
| `unity-project/` | the same model in Unity 6, controller and motor in C#, with edit mode tests |
| `unity/` | the finished web build of the Unity project |

## Run it

```bash
node cabinet/test.mjs
python cabinet/textures.py
blender -b --factory-startup -P cabinet/model.py -- some/folder
npx gltfpack -i some/folder/cabinet.glb -o cabinet/cabinet.glb -cc -kn -km -ke -kv -vpf -vtf -vt 10 -vc 6 -vn 8
```

Copy `cabinet.fbx` and `materials.json` from the same folder to `unity-project/Assets/Model/` after a change to the model. In Unity, run the tests in the Test Runner. `Build.Web` in `Assets/Editor/Build.cs` creates the scene and the web build.

`textures.py` also writes PNG copies for Unity. It needs numpy, Pillow and the font Bahnschrift, which comes with Windows.

## The model

The contactors follow the drawing in the [Siemens 3RT2016 data sheet](https://shop.eu.oilon.com/wp-content/uploads/sites/3/2025/10/36323242-3rt20161ap01_datasheet_en.pdf): 45 x 58 x 73 mm, ten screw terminals, coil for 230 V. The motor has the frame size of the one below, 112 M: the shaft is 112 mm above the feet, 28 mm thick and 60 mm long. The other devices have usual sizes but are my own design, and nothing carries a brand name.

Wire colours: brown, black and grey for the three phases, red for 230 V control, dark blue for 24 V, light blue for neutral, green and yellow for earth. The wires show how a cabinet is laid out. They are not a complete circuit diagram.

## How the motor is calculated

The values come from the [data sheet of a 4 kW motor](https://content.abf.store/productmedia-abf/171d65e17516d0801ca6c236f63726acbb5cf221_966729_6.pdf) (Siemens 1LE1003-1BB2): 7.9 A, 1460 rpm, 26 Nm, 7.1 times the current and 2.4 times the torque at the start, 3.7 times the torque at breakdown. The torque follows Kloss' formula up to the breakdown torque and a straight line from there to the starting torque. `test.mjs` compares the current with the data sheet at start, full, three-quarter and half load.

In star every winding gets 230 V instead of 400 V. The motor then draws a third of the current from the mains and has a third of the torque. The load is a fan, so it grows with the square of the speed.

When delta closes, the field that is still in the motor meets the mains and causes a short current peak. Siemens [measured](https://support.industry.siemens.com/cs/document/24499345) 0.8 times the starting current with the better wiring and 1.37 times with the other one. A cabinet with one delta contactor can only have the better wiring for one direction, here for turning right. Siemens uses a second delta contactor for that.

The overload relay sits in the wires to the windings and is set to 0.58 times the rated current. It adds up the square of the current over time and trips like a class 10 relay. The inertia of the fan is my own estimate.

`three.js` is a bundle of three.js and the meshopt decoder, both under the MIT license.
