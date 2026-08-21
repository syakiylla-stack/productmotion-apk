[app]

title = Product Motion
package.name = productmotion
package.domain = org.productmotion

source.dir = .
source.include_exts = py,png,jpg,jpeg,webp

version = 1.0

requirements = python3,kivy,opencv,numpy,plyer,pyjnius

orientation = portrait

fullscreen = 0

android.api = 35
android.minapi = 24

android.archs = arm64-v8a

android.permissions = READ_MEDIA_IMAGES,READ_MEDIA_VIDEO,WRITE_EXTERNAL_STORAGE

android.accept_sdk_license = True

android.enable_androidx = True

p4a.bootstrap = sdl2

[buildozer]

log_level = 2

warn_on_root = 0
