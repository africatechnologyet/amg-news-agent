const {renderExplainer}=await import("/home/claude/ev/repo/core/render/render-video.mjs");
const [a,d,o]=process.argv.slice(2);await renderExplainer({target:"amg-sat",aspect:"9:16",fps:30,startTime:+a,duration:+d,outMp4:o});process.exit(0)
