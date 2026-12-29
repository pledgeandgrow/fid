;;; emacs_check.el --- editors/emacs/fides.el exercised in batch Emacs (TL10)
;;
;; Run by scripts/tl/editor-check.sh:
;;   emacs --batch -Q -l scripts/tl/emacs_check.el <config> <file.fd>
;; `fid' must be on PATH.  Checks, one "ok"/"FAIL" line each: .fd files open
;; in fides-mode, eglot knows `fid lsp` for it, turning the mode on starts
;; eglot, the server connects and publishes diagnostics for the file's
;; error.  Exit status 1 on any FAIL.

(require 'cl-lib)
(defvar ec-fails 0)
(defun ec-check (ok what &optional detail)
  (if ok
      (princ (format "ok   emacs: %s\n" what))
    (setq ec-fails (1+ ec-fails))
    (princ (format "FAIL emacs: %s%s\n" what (if detail (format " (%s)" detail) "")))))

(let* ((config (nth 0 command-line-args-left))
       (file (nth 1 command-line-args-left)))
  (setq command-line-args-left nil)
  (load (expand-file-name config) nil t)
  (require 'eglot)
  (ec-check (eq (assoc-default "dir/x.fd" auto-mode-alist #'string-match) 'fides-mode)
            "auto-mode-alist maps x.fd to fides-mode"
            (format "%S" (assoc-default "dir/x.fd" auto-mode-alist #'string-match)))
  (ec-check (not (eq (assoc-default "dir/x.fdx" auto-mode-alist #'string-match) 'fides-mode))
            "auto-mode-alist leaves x.fdx alone")
  (ec-check (equal (alist-get 'fides-mode eglot-server-programs) '("fid" "lsp"))
            "eglot-server-programs runs `fid lsp' for fides-mode"
            (format "%S" (alist-get 'fides-mode eglot-server-programs)))
  ;; Turning fides-mode on starts eglot: the mode's body or its hook calls
  ;; eglot-ensure, which runs the `eglot' command when eglot is loaded and
  ;; `fid' is on PATH.  Judged by that call, not by reading the mode's
  ;; definition: walking that function object as a list found nothing on
  ;; Emacs 30.2 (CI run 52635367998).  The command then waits for a command
  ;; loop that batch Emacs does not run, so the server is started below the
  ;; way it would be
  (defvar ec-eglot-called nil)
  (advice-add 'eglot :before (lambda (&rest _) (setq ec-eglot-called t)))
  (find-file file)
  (ec-check (eq major-mode 'fides-mode) "the file opens in fides-mode" (format "%S" major-mode))
  (ec-check ec-eglot-called "turning on fides-mode starts eglot"
            (format "hook %S, eglot loaded %s, fid on PATH %s" fides-mode-hook
                    (if (featurep 'eglot) "yes" "no")
                    (if (executable-find fides-lsp-program) "yes" "no")))
  (let ((server (or (eglot-current-server)
                    (condition-case err
                        (progn (apply #'eglot (eglot--guess-contact)) (eglot-current-server))
                      (error (ec-check nil "eglot starts the server" (error-message-string err)) nil)))))
    (when server
      (ec-check (jsonrpc-running-p server) "server fid connected")
      (let ((deadline (+ (float-time) 30)))
        (while (and (null (flymake-diagnostics)) (< (float-time) deadline))
          (when (fboundp 'flymake-start) (ignore-errors (flymake-start)))
          (accept-process-output nil 0.5)))
      (ec-check (flymake-diagnostics) "diagnostics published for the file's error")
      (when (flymake-diagnostics)
        (let ((d (car (flymake-diagnostics))))
          (princ (format "     first diagnostic: line %d: %s\n"
                         (line-number-at-pos (flymake-diagnostic-beg d))
                         (car (split-string (flymake-diagnostic-text d) "\n"))))))
      (ignore-errors (eglot-shutdown server)))))
(kill-emacs (if (= ec-fails 0) 0 1))
;;; emacs_check.el ends here
