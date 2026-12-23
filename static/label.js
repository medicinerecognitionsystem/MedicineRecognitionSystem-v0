/**
 * What the backend answers, as medicines to show and sentences to say. The phone
 * apps have the same rules, in their ScanResult, Medicine and SpokenResult.
 */

const LEADING_PURPOSE = /^\s*purposes?\b[\s:]*/i;
const LEADING_DO_NOT_USE = /^\s*do not use\b[\s:]*/i;

/**
 * One entry per medicine. The answer is three parallel fields: joined names and
 * two lists. A short, missing or wrongly-typed field leaves a blank section.
 */
export function medicinesIn({ genericName, purpose, do_not_use: doNotUse } = {}) {
  const names = (typeof genericName === "string" ? genericName : "")
    .split(",")
    .map((name) => name.trim())
    .filter(Boolean);
  const purposes = strings(purpose);
  const warnings = strings(doNotUse);
  // Whichever field describes the most medicines, so nothing sent is lost.
  const count = Math.max(names.length, purposes.length, warnings.length);

  return Array.from({ length: count }, (_, i) => ({
    name: names[i] ?? "",
    purpose: purposes[i] ?? "",
    warning: warnings[i] ?? "",
  }))
    .filter(({ name, purpose, warning }) => name || purpose || warning)
    .map(({ name, purpose, warning }) => {
      const rest = LEADING_DO_NOT_USE.test(warning)
        ? capitalised(warning.replace(LEADING_DO_NOT_USE, ""))
        : "";
      return {
        name: name || "Unnamed medicine",
        purpose: capitalised(purpose.replace(LEADING_PURPOSE, "")),
        // The title says it, so the text need not repeat it.
        warningTitle: rest ? "Do not use" : "Warning",
        warning: rest || warning,
      };
    });
}

function strings(value) {
  return Array.isArray(value) ? value.map((item) => String(item ?? "").trim()) : [];
}

/** A purpose that reads on from "used", such as "for the relief of pain". */
const READS_ON_FROM_USED = /^(for|to|as)\b/;
/** A purpose that names an effect, so "used as a ..." would not be English. */
const NAMES_AN_EFFECT = /^(temporar|reliev|help|treat|provid|prevent|reduc|aids |use)|\brelief$/;
const LONGEST_NAME_OF_A_KIND = 60;

/** What can follow "do not use it"; anything else follows "do not use". */
const FOLLOWS_IT =
  /^(if|with|for|on|in|when|while|unless|until|during|after|before|more|longer|right|at|as|to|together|near|over|by)\b/;

/**
 * Labels list these as separate points, but openFDA runs the points together,
 * which would tie one to the end of the point before it.
 */
const RUN_ON_POINT = new RegExp(
  "(?<=[a-z0-9)])(?<!\\bor)(?<!\\band)(?<!\\btogether)(?<!\\balong)\\s+" +
    "(?=with any other drug containing\\b" +
    "|right before or after heart surgery\\b" +
    "|if you are now taking a prescription monoamine\\b)",
  "g",
);

/**
 * The result as someone would say it, one sentence per item: "The medicine you
 * scanned is Ibuprofen. It is commonly used as a pain reliever or fever reducer.
 * However, do not use it if ..." Only the joining words are ours; what the label
 * says is never left out.
 */
export function spokenSentences(medicines) {
  if (medicines.length === 1) {
    return [`The medicine you scanned is ${medicines[0].name}.`, ...describe(medicines[0])];
  }
  const names = medicines.map(({ name }) => name);
  const list = `${names.slice(0, -1).join(", ")} and ${names.at(-1)}`;
  return [
    `You scanned ${names.length} medicines: ${list}.`,
    ...medicines.flatMap((medicine) => describe(medicine, medicine.name)),
  ];
}

/** Without a name it is the only medicine, which is simply "it". */
function describe(medicine, name) {
  const sentences = [];
  if (medicine.purpose) sentences.push(spokenPurpose(plain(medicine.purpose), name));
  if (medicine.warning) {
    // "It" needs a medicine to refer to.
    const subject = medicine.purpose || !name ? "it" : name;
    sentences.push(...spokenWarning(medicine, subject).split(/(?<=[a-z)][.!?])\s+/).map(capitalised));
  }
  return sentences.length ? sentences : [`There are no label details for ${name ?? "it"}.`];
}

function spokenPurpose(purpose, name) {
  const subject = name ?? "It";
  if (READS_ON_FROM_USED.test(purpose)) return finished(`${subject} is commonly used ${purpose}`);
  if (purpose.length > LONGEST_NAME_OF_A_KIND || NAMES_AN_EFFECT.test(purpose)) {
    return finished(`${name ? `${name}'s` : "Its"} purpose, according to the label, is: ${purpose}`);
  }
  const article = /^[aeiou]/.test(purpose) ? "an" : "a";
  return finished(`${subject} is commonly used as ${article} ${purpose}`);
}

function spokenWarning({ warningTitle, warning }, subject) {
  if (warningTitle !== "Do not use") {
    return finished(`However, the label has this warning. ${warning}`);
  }
  const rest = plain(warning).replace(RUN_ON_POINT, ", or ");
  return finished(`However, do not use ${FOLLOWS_IT.test(rest) ? `${subject} ` : ""}${rest}`);
}

/** Ready to continue a sentence: no bullet, small first letter, "or" for a slash. */
function plain(text) {
  const words = text
    .replace(/^[^\p{L}\p{N}]+/u, "")
    .replaceAll("and/or", "or")
    .replace(/(?<=[a-z]{3})\s*\/\s*(?=[a-z]{3})/g, " or ");
  const isAcronym = /^.\p{Lu}/u.test(words);
  return isAcronym ? words : words.charAt(0).toLowerCase() + words.slice(1);
}

function finished(sentence) {
  const trimmed = sentence.trim();
  return /[.!?]$/.test(trimmed) ? trimmed : `${trimmed}.`;
}

function capitalised(text) {
  const trimmed = text.trim();
  return trimmed.charAt(0).toUpperCase() + trimmed.slice(1);
}
