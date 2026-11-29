---
layout: page
title: Gamaka
description: Touch-based pitch-control interface that records your pitch trajectory as you slide between notes, with optional tilt control. <br> <code>JavaScript</code> <code>Web Audio API</code> <code>Bootstrap</code>
img: assets/img/project/gamaka.png
category: music
---

[Live Demo](https://sohamapps.rf.gd/gamaka/motion.html) · [Source Code](https://github.com/sohamkorade/gamaka)

Gamaka is a pitch slider inspired by GeoShred. Touch the screen and slide to glide between notes, the way a vocalist or instrumentalist shapes a gamaka. The graph shows your pitch over time in Western note names on the left and Sargam on the right. Your performance can be recorded, replayed, and exported as CSV.

Quick start:

- Open the live demo and pick the tonic (Sa) from the Tonic dropdown
- Turn on Snap to Notes if you want the pitch to lock to the nearest note, or leave it off for free glides
- Touch and slide on the graph to play; the trace shows your pitch as you go
- Use Zoom and Fit to adjust the view, or Full Screen for a larger graph

Recording and replay:

- Each touch on the graph is recorded from the moment you press until you lift your finger
- Press Play to replay the selected recording, then Pause or Stop to end playback
- Turn on Loop to repeat playback, and use Speed to slow down or speed up the replay
- Download CSV saves the pitch trajectory; Load CSV loads one back from a file

Motion control:

- Turn on Motion Control and choose an axis (pitch, roll, or yaw) to move the pitch by tilting your phone or laptop
- Hold the device in your neutral position and press Calibrate to set the zero point
- Adjust Range (15° to 90°, default ±45°) to control how far a tilt moves the pitch
- Motion works only on devices with orientation sensors; on iOS you must allow motion access when prompted
