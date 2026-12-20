"""Draw true orthographic views from the same meshes fed to the slicer, with off-screen VTK."""

import json
import sys
from pathlib import Path

import numpy as np
import vtk
from PIL import Image
from vtk.util.numpy_support import vtk_to_numpy


def draw(folder):
    scene = vtk.vtkRenderer()
    window = vtk.vtkRenderWindow()
    window.SetOffScreenRendering(1)
    window.AddRenderer(scene)
    window.SetMultiSamples(4)
    scene.SetBackground(238 / 255, 243 / 255, 244 / 255)
    lights = vtk.vtkLightKit()
    lights.SetKeyLightIntensity(0.92)
    lights.SetKeyLightAzimuth(-28.0)
    lights.SetKeyLightElevation(45.0)
    lights.SetKeyToFillRatio(2.9)
    lights.SetKeyToHeadRatio(5.0)
    lights.SetKeyToBackRatio(2.1)
    lights.SetMaintainLuminance(True)
    lights.AddLightsToRenderer(scene)
    objects = json.loads((folder / "plate.json").read_text())["plates"][0]["objects"]
    for obj in objects:
        reader = vtk.vtkSTLReader()
        reader.SetFileName(obj["path"])
        reader.Update()
        mapper = vtk.vtkPolyDataMapper()
        mapper.SetInputData(reader.GetOutput())
        actor = vtk.vtkActor()
        actor.SetMapper(mapper)
        prop = actor.GetProperty()
        prop.SetColor(0.235, 0.326, 0.38)
        prop.SetAmbient(0.25)
        prop.SetDiffuse(0.76)
        prop.SetSpecular(0.115)
        prop.SetSpecularPower(26)
        actor.SetPosition(obj["pos_x"][0], obj["pos_y"][0], 0)
        scene.AddActor(actor)
    for key, delta, scale in [
        ("Top", (0, 0, 500), 128),
        ("Plate", (174, -405, 523), 155 if len(objects) > 5 else 96),
    ]:
        camera = scene.GetActiveCamera()
        camera.SetViewUp(0, 1, 0)
        focus = np.array([128, 128, 0 if key == "Top" else (32 if len(objects) > 5 else 6)])
        camera.SetFocalPoint(*focus)
        camera.SetPosition(*(focus + np.array(delta)))
        camera.ParallelProjectionOn()
        camera.SetParallelScale(scale)
        scene.ResetCameraClippingRange()
        pixels = 2048
        window.SetSize(pixels, pixels)
        window.Render()
        capture = vtk.vtkWindowToImageFilter()
        capture.SetInput(window)
        capture.ReadFrontBufferOff()
        capture.SetInputBufferTypeToRGB()
        capture.Update()
        buf = vtk_to_numpy(capture.GetOutput().GetPointData().GetScalars())
        img = Image.fromarray(np.flipud(buf.reshape((pixels, pixels, 3))))
        img.save(folder / (key + ".png"))
        if key == "Plate":
            for size, name in [(512, "plate_1.png"), (128, "plate_1_small.png")]:
                img.resize((size, size), Image.Resampling.LANCZOS).save(folder / name)
    window.Finalize()


if __name__ == "__main__":
    for f in sys.argv[1:]:
        draw(Path(f))
