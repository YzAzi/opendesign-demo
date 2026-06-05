const fs = require("fs");

const MARKER = "<!-- opendesign-check-report -->";
const REPORT_PATH = "opendesign-check-report.md";
const MAX_COMMENT_CHARS = 60000;

module.exports = async ({ github, context, core }) => {
  if (!context.payload.pull_request) {
    core.info("Not a pull_request event; skipping OpenDesign PR comment.");
    return;
  }

  if (!fs.existsSync(REPORT_PATH)) {
    core.warning(`OpenDesign report not found at ${REPORT_PATH}; skipping PR comment.`);
    return;
  }

  const { owner, repo } = context.repo;
  const issue_number = context.payload.pull_request.number;
  const runUrl = `${context.serverUrl}/${owner}/${repo}/actions/runs/${context.runId}`;
  const artifactNote = `Full report is also available as the \`opendesign-check-report\` workflow artifact.`;

  let report = fs.readFileSync(REPORT_PATH, "utf8");
  const originalLength = report.length;

  if (report.length > MAX_COMMENT_CHARS) {
    report = `${report.slice(0, MAX_COMMENT_CHARS)}\n\n_Report truncated from ${originalLength} characters. ${artifactNote}_`;
  }

  const body = [
    MARKER,
    "## OpenDesign Check Report",
    "",
    `[Workflow run](${runUrl})`,
    "",
    "<details open>",
    "<summary>Requirement drift report</summary>",
    "",
    report,
    "",
    "</details>",
  ].join("\n");

  try {
    const comments = await github.paginate(github.rest.issues.listComments, {
      owner,
      repo,
      issue_number,
      per_page: 100,
    });

    const previous = comments.find((comment) => {
      return comment.user && comment.user.type === "Bot" && comment.body && comment.body.includes(MARKER);
    });

    if (previous) {
      await github.rest.issues.updateComment({
        owner,
        repo,
        comment_id: previous.id,
        body,
      });
      core.info(`Updated existing OpenDesign PR comment: ${previous.id}`);
    } else {
      const created = await github.rest.issues.createComment({
        owner,
        repo,
        issue_number,
        body,
      });
      core.info(`Created OpenDesign PR comment: ${created.data.id}`);
    }
  } catch (error) {
    const message = error && error.message ? error.message : String(error);
    core.warning(`Could not publish OpenDesign PR comment: ${message}`);
    core.warning("This is commonly caused by read-only tokens on forked pull requests. The workflow artifact still contains the report.");
  }

  await core.summary
    .addHeading("OpenDesign Check")
    .addLink("Workflow run", runUrl)
    .addRaw("\n\n")
    .addRaw(report)
    .write();
};
