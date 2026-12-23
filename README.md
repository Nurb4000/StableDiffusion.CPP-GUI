# StableDiffusion.CPP-GUI


This is a super KISS webGUI for stable diffusion.cpp tailored to what i needed, so wont I pretend its 'feature complete' for the masses.  I also wanted to keep dependencies to a bare minimum to run anywhere. So all it needs is python, flask and pillow. It can serve as a startling point for others and is easy to add more variables, so figured id share.  Future features may include image "up-sizing".

It basically runs a unique canned command-line for each model, with the option for a few variables via the GUI. Shows a preview of the image and will let you download it + the parameters used as a zip.  In my case, most of the time i use the same parameters every time for a specific model, so why clutter up the interface?  It also cleans up the image folder so you don't end up with a lot of trash in there after downloading.  

Current variables

    Model Name - shows special models configured in `app.py`, plus any generic/stock diffusion models auto-discovered from `models/GenericDiffusion/` (the filename, without extension, becomes the dropdown name). Drop a compatible model file in that folder and refresh the page to see it.
    Lora Name - scans the `loras/` folder (on page load) for your list. It defaults to none.
    Width and Height - defaults  of 1024x768.
    Seed - defaults to random.
    Steps - defaults to 10 
    File name - it defaults to using the date/time.
    More may be added later, but no current plans to add more.

Now supports reference images + Strength 

Its using a dark mode, but you can always change the CSS.

It currently exposes the IP to all of your network. You can change that if needed by changing the published ip from 0.0.0.0 when it calls flask, at the bottom of the code. Change the port there too, if needed. 

To run:

    Copy the SD.CPP command line binary to the root folder of the project (e.g. `bin/sd-cli`), which can be downloaded or easily built from their instructions if they dont have a binary for you. The project is at https://github.com/leejet/stable-diffusion.cpp/tree/master
    Place any generic/stock diffusion models you want in `models/GenericDiffusion/`. These are auto-discovered and share the standard CLI options (dpm++2m + karras), so you don't need to hard-code them.
    Place any special-model files (and their vae/llm/etc.) in `models/` as referenced by their config.
    Place any loras you want to use in the `loras/` folder.
    Configure special/non-generic models in `app.py` under `MODEL_CONFIGS` (see `z Image Turbo` for an example). Generic models do not need an entry. Check the SD.CPP CLI documentation for the exhaustive list of possible parameters.
    Start the server like any other python app :     "python app.py"
    Note - If you have an older version of flask, there is a section to edit to accommodate versions lower then 2.0 so edit that as needed too.

And an obligatory screenshot

<img width="686" height="828" alt="image" src="https://github.com/user-attachments/assets/b7cc5bb7-ee3b-4ef7-8b2c-90b11232542a" />

Reference image for above

<img width="433" height="219" alt="image" src="https://github.com/user-attachments/assets/0b004372-9121-44eb-be45-a530419a366e" />




