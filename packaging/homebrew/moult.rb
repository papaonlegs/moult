class Moult < Formula
  desc "Notes shared by AI agents, on one machine or several"
  homepage "https://github.com/papaonlegs/moult"
  if OS.mac?
    url "https://github.com/papaonlegs/moult/releases/download/v0.6.10/moult-0.6.10-macos-arm64.tar.gz"
    sha256 "@MAC_SHA256@"
  else
    url "https://github.com/papaonlegs/moult/releases/download/v0.6.10/moult-0.6.10-linux-x86_64.tar.gz"
    sha256 "@LINUX_SHA256@"
  end
  license "MIT"

  on_macos do
    depends_on arch: :arm64
    depends_on macos: :sequoia
  end

  on_linux do
    depends_on arch: :x86_64
  end

  def install
    bin.install "moult"
    generate_completions_from_executable(bin/"moult", "completions")
  end

  def caveats
    text = "Run `moult setup` to set up your agent."
    text += <<~EOS if OS.linux?

      If you ran `moult setup` with 0.3.0 from Homebrew, run it once more: the
      settings name a folder that Homebrew deletes. For Claude Code, also do
        claude mcp remove --scope user moult
      and then the `claude mcp add` that `moult setup claude` ends with.
    EOS
    text += <<~EOS if OS.mac?

      The program for Macs is experimental. It is made by xymoxy's fork of Rattle,
      and the proofs cover less there:
        https://github.com/papaonlegs/moult/blob/main/docs/proofs.md#the-program-for-macs
    EOS
    text
  end

  test do
    assert_equal "moult #{version}", shell_output("#{bin}/moult --version").strip
    system bin/"moult", "selftest"
  end
end
