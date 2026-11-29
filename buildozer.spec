[app]
title = Odisha ER Finder
package.name = odishaerfinder
package.domain = org.odisha.emergency
source.dir = .
source.include_exts = py,db,json,kv
version = 0.1.0
requirements = python3,kivy,plyer,sqlite3
orientation = portrait
android.permissions = ACCESS_FINE_LOCATION,ACCESS_COARSE_LOCATION
android.api = 33
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a

[buildozer]
log_level = 2
warn_on_root = 1
