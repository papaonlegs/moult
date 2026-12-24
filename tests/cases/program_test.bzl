"""`bazel test` for a self-checking program: it passes if the program exits with 0."""

def _program_test_impl(ctx):
    test = ctx.actions.declare_file(ctx.label.name)
    ctx.actions.symlink(output = test, target_file = ctx.executable.program, is_executable = True)
    return DefaultInfo(executable = test, runfiles = ctx.runfiles([ctx.executable.program]))

program_test = rule(
    implementation = _program_test_impl,
    attrs = {"program": attr.label(executable = True, cfg = "target", mandatory = True)},
    test = True,
)
