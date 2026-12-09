// Селектори залежать від верстки SoundCloud
const $ = (s) => document.querySelector(s);
let wasPlaying = false;

function report() {
  const playing = !!$(".playControls__play.playing");
  if (!playing && !wasPlaying) return; // щоб друга вкладка не збивала статус
  wasPlaying = playing;
  const link = $(".playbackSoundBadge__titleLink");
  const bar = $(".playbackTimeline__progressWrapper");
  const cover = $(".playbackSoundBadge__avatar span[style]");
  const art = cover?.style.backgroundImage.match(/url\("(.+?)"\)/)?.[1] || "";
  try {
    chrome.runtime.sendMessage({
      playing,
      title: link?.title || "",
      artist: $(".playbackSoundBadge__lightLink")?.title || "",
      url: link ? link.href.split("?")[0] : "",
      art: art.replace(/-t\d+x\d+\./, "-t500x500."),
      position: Number(bar?.getAttribute("aria-valuenow") || 0),
      duration: Number(bar?.getAttribute("aria-valuemax") || 0),
    });
  } catch (e) {
    clearInterval(timer); // розширення перезавантажили, треба оновити вкладку
  }
}
const timer = setInterval(report, 2000);
