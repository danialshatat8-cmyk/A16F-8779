[app]
title = ANIME STUDIO AI
package.name = animestudioai
package.domain = com.animestudio
source.dir = .
source.include_exts = py,json,md,txt,png,jpg,jpeg,webp,ttf
source.include_patterns = bin/ffmpeg,bin/ffprobe
version = 0.21.0
requirements = python3,kivy,pillow,pyjnius,arabic-reshaper,python-bidi
orientation = portrait
fullscreen = 0
android.permissions = INTERNET,READ_MEDIA_VIDEO,READ_MEDIA_IMAGES,READ_EXTERNAL_STORAGE
android.api = 35
android.minapi = 23
android.ndk = 25b
android.archs = arm64-v8a
android.accept_sdk_license = True
android.allow_backup = False
p4a.branch = develop

[buildozer]
log_level = 2
warn_on_root = 1
