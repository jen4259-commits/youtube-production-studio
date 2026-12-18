#!/bin/bash
"$HOME/Desktop/OMEGA_STUDIO_OS/omega-ctl" status | grep -q "\[OK\]   Backend" || "$HOME/Desktop/OMEGA_STUDIO_OS/omega-ctl" start
open "http://localhost:3001"
