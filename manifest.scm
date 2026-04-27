(use-modules (guix packages)
             (gnu packages python)
             (gnu packages rust-apps)
             (gnu packages compression))

(packages->manifest
 (list python
       uv
       zlib))
