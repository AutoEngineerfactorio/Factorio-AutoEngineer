@echo off
cd /d D:\AI\Factorio-AutoEngineer-Source
if not exist ".local\factorio-training\community-index\catalog.sqlite" python training\fast_community_catalog.py build
start "AutoEngineer Blueprint Library" /min python training\fast_catalog_browser.py
timeout /t 2 >nul
start "" http://127.0.0.1:5181/
