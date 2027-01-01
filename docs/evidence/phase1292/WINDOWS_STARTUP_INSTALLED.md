# Windows observation startup — installed

Product Owner explicitly authorized installation for the current Windows user.
The per-user task TMO-NEXT-Observation-c6f81e9c1a42257b55886398
was registered successfully. It was not started manually. No reboot or
logoff was requested. Task Scheduler reports Ready, Interactive logon,
Limited run level, one trigger and one action matching the stable executable.

The permanent onedir release is under
%LOCALAPPDATA%/Programs/TMO-NEXT/releases/9342962421a4d044ba1008aed6a6564d98a55fdc/.
Its TMO-NEXT.exe SHA-256 is
e48f9421fcdc01fb89ff0116e3e8926bae37c09c8730174803043bf82c34820a.
The packaged smoke passed before registration. The task invokes supervisor
mode with the existing local TMO workspace. No live capture was started.

Windows normalized the trigger user to the current account name and omitted
default RunLevel in its exported XML. The verifier now binds that account to
the current SID, checks the principal SID and task URI, accepts the default
LeastPrivilege and explicitly expects the observed unified scheduling engine.
The actual exported task passed verification. No task changes were made
during this verifier correction.

## Evidence

Windows Python 3.14, offscreen Qt:
python -m unittest unit.test_observation_startup
8 passed in 0.063 seconds.

python -m unittest discover -s tests
385 passed in 471.728 seconds.

Esteban independently APPROVED the normalization delta. Task registration
and configuration are verified. Actual execution at a subsequent Windows
logon and recovery after reboot remain NOT_RUN. The task has not been
launched manually. Windows must be logged on and awake within the original
capture window. An expired observation must not be marked successful.

The existing El Universal capture and worker were not modified or restarted
by this work. The installed startup task can be removed with the documented
configuration tool after explicit owner consent.
