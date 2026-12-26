# typed: false
# frozen_string_literal: true

# Homebrew formula for Fid (macOS). Draft: fill in sha256 per release and
# publish through a tap, e.g. github.com/pledgeandgrow/homebrew-fid.
class Fid < Formula
  desc "Systems language with borrow checking, capability grants and effect tracking; self-hosted compiler, no LLVM, no GC"
  homepage "https://fid-lang.org"
  version "0.8.9-unstable.1"
  license "MIT"

  on_macos do
    on_arm do
      url "https://github.com/pledgeandgrow/fid/releases/download/v#{version}/fid-aarch64-macos.tar.gz"
      sha256 "SHA256HERE"
    end
    on_intel do
      url "https://github.com/pledgeandgrow/fid/releases/download/v#{version}/fid-x86_64-macos.tar.gz"
      sha256 "SHA256HERE"
    end
  end

  def install
    # The archive holds bin/fid with stdlib/ and runtime/ beside it; fid finds
    # stdlib relative to that layout, so keep the tree under libexec.
    libexec.install Dir["*"]
    bin.install_symlink libexec/"bin/fid"
  end

  test do
    system bin/"fid", "version"
  end
end
