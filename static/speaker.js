/** Reads sentences aloud with the browser's own text-to-speech. */
export class Speaker {
  static isSupported = "speechSynthesis" in window;

  #isSpeaking = false;
  /** The end of the current reading. Tells it from one that was stopped. */
  #last = null;
  #onChange;

  /** @param {(isSpeaking: boolean) => void} onChange */
  constructor(onChange) {
    this.#onChange = onChange;
    // Browsers otherwise talk on after the page is gone.
    window.addEventListener("pagehide", () => this.stop());
  }

  get isSpeaking() {
    return this.#isSpeaking;
  }

  speak(sentences) {
    if (!Speaker.isSupported) return;
    this.stop();
    const utterances = sentences.map((sentence) => {
      const utterance = new SpeechSynthesisUtterance(sentence);
      // The labels are in English, whatever the browser is set to.
      utterance.lang = navigator.language.startsWith("en") ? navigator.language : "en-US";
      return utterance;
    });
    this.#last = utterances.at(-1);
    for (const utterance of utterances) {
      const isOver = () => utterance === this.#last && this.#set(false);
      utterance.addEventListener("end", isOver);
      // Also when the browser refuses to talk before the first click.
      utterance.addEventListener("error", isOver);
      speechSynthesis.speak(utterance);
    }
    this.#set(true);
  }

  stop() {
    if (!this.#isSpeaking) return;
    this.#last = null;
    speechSynthesis.cancel();
    this.#set(false);
  }

  #set(isSpeaking) {
    this.#isSpeaking = isSpeaking;
    this.#onChange(isSpeaking);
  }
}
