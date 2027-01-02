/** @odoo-module **/
/**
 * OPENROLE P1 — every word the "Open a role" screen draws from code, as `_t`
 * getters (a literal inside an attribute expression is never extracted for
 * translation, G-6 / RFIT rule 4). Template text nodes are extracted on their
 * own and stay in role_studio.xml.
 */
import { _t } from "@web/core/l10n/translation";

/** DR1: the nine steps — three required, Stages, Interviews, Advert, Application form,
 *  Where it goes, Check and open. Keys are the refusal `step` the server answers
 *  with (G-5) and equal `role_studio.STEPS` on the server. */
export function roleSteps() {
    return [
        {key: "role", group: "required", title: _t("The role"),
         heading: _t("What role are you opening?"), lead: _t("The name, the team and why it is needed."),
         lockHint: _t("Name the role first")},
        {key: "signoff", group: "required", title: _t("Budget and sign-off"),
         heading: _t("Who agrees the cost of this role?"), lead: _t("Nothing is sent until you open the role."),
         lockHint: _t("Name the role first")},
        {key: "team", group: "required", title: _t("Hiring team"),
         heading: _t("Who is hiring for this role?"), lead: _t("They see the role and its candidates."),
         lockHint: _t("Name the role first")},
        {key: "stages", group: "optional", title: _t("Stages"),
         heading: _t("Which stages will candidates go through?"),
         lead: _t("Start from a template, then remove what this role does not need."),
         lockHint: _t("Name the role first")},
        {key: "interviews", group: "optional", title: _t("Interviews"),
         heading: _t("Who interviews, and how?"),
         lead: _t("Set each round once. It fills in the booking for you."),
         lockHint: _t("Name the role first")},
        {key: "advert", group: "optional", title: _t("Advert"),
         heading: _t("What will candidates read?"),
         lead: _t("Start from a template. Change the words to fit this role."),
         lockHint: _t("Name the role first")},
        {key: "form", group: "optional", title: _t("Application form"),
         heading: _t("What do candidates fill in?"),
         lead: _t("Pick a form, then take out what this role does not need."),
         lockHint: _t("Name the role first")},
        {key: "places", group: "optional", title: _t("Where it goes"),
         heading: _t("Where should this role be seen?"),
         lead: _t("Pick the places. It goes out when you open the role."),
         lockHint: _t("Name the role first")},
        {key: "check", group: "finish", title: _t("Check and open"),
         heading: _t("Ready to open this role?"), lead: _t("One button does the rest."),
         lockHint: _t("Name the role first")},
    ];
}

export function railGroups() {
    return {required: _t("Required"), optional: _t("From the kind of role"), finish: _t("Finish")};
}

/** Why it is needed — short tile titles; the line is the system's own label
 *  for the role type (the same words the role page shows). */
export function roleTypeTitles() {
    return {
        new_role: _t("New role"),
        growth: _t("One more"),
        replacement: _t("Replacement"),
        sensitive_replacement: _t("Quiet replacement"),
    };
}

/** Kind of role (DR6) — the title is the system's own label for the kind;
 *  the line says what it covers. */
export function kindLines() {
    return {
        operations: _t("Field, farm and factory work"),
        tech: _t("Engineering, data and product"),
        non_tech: _t("Finance, HR and other office roles"),
        gtm: _t("Selling and growing the business"),
        other: _t("None of these fits"),
    };
}

/** DR4 — the four ways a role's cost is agreed. */
export function signoffTiles() {
    return [
        {value: "ask", title: _t("Ask the manager"), line: _t("They get a short page to fill in")},
        {value: "figures", title: _t("I have the figures"), line: _t("You send the request in yourself")},
        {value: "agreed", title: _t("Already agreed"), line: _t("Agreed outside the system")},
        {value: "none", title: _t("No sign-off needed"), line: _t("A replacement for someone who left")},
    ];
}

export function words() {
    return {
        crumbHiring: _t("Hiring"),
        newRole: _t("New role"),
        backLabel: _t("Back to Hiring"),
        draftChip: _t("Being set up"),
        rail: _t("Steps to open a role"),
        aside: _t("The role so far"),
        notSet: _t("Not set"),
        noneOnlyReplacement: _t("Only for replacements — a new seat needs sign-off"),
        titlePlaceholder: _t("For example, Field Officer"),
        wherePlaceholder: _t("For example, Can Tho farm"),
        levelPlaceholder: _t("For example, Senior"),
        notePlaceholder: _t("Anything the manager should know"),
        needsPlaceholder: _t("Three or four things they must be able to do"),
        searchPlaceholder: _t("Type a name"),
        choose: _t("Choose…"),
        usualCountries: _t("Usual countries"),
        otherCountries: _t("Other countries"),
        confidentialLine: _t("Kept off the careers page and referrals"),
        fewerSeats: _t("One fewer person"),
        moreSeats: _t("One more person"),
        change: _t("Change"),
        clear: _t("Clear"),
        noMatch: _t("Nobody matches that name"),
        noEmail: _t("No work email"),
        needName: _t("Give the role a name."),
        needDept: _t("Choose the department."),
        accessDenied: _t("Opening a role is for the hiring team. Ask your talent lead."),
        saveFailed: _t("That could not be saved. Check your answers and try again."),
        leaveTitle: _t("Leave without saving?"),
        leaveLine: _t("Your latest changes have not been saved."),
        leaveOk: _t("Leave screen"),
        cancelTitle: _t("Cancel this set-up?"),
        cancelLine: _t("The role is closed and stays in the list as cancelled."),
        cancelOk: _t("Cancel the set-up"),
        keep: _t("Keep setting up"),
        confirmed: _t("The sign-off is confirmed."),
        openRole: _t("Open the role"),
        goRole: _t("Go to the role"),
        restored: _t("Your unsaved answers are back."),
        startAgain: _t("Start again"),
        budgetTitle: _t("Budget check"),
        nextTitle: _t("When you open it"),
        within: _t("Within budget"),
        unknown: _t("No budget to compare with"),
        managerFills: _t("The manager types the cost on their page. It is compared with the budget then."),
        tryFigure: _t("Try a yearly figure"),
        leftIn: _t("Left in the budget"),
        thisRole: _t("This role"),
        toldIfOver: _t("Told if over"),
        nobodyNamed: _t("Nobody named yet"),
        finishFirst: _t("Finish step 1 first"),
        couldNotOpen: _t("This role could not be opened here."),
        tryAgain: _t("Try again"),
        // OPENROLE P2 — step 4 and the journey card
        usualSetup: _t("Open with the usual set-up"),
        suggested: _t("Suggested — check it"),
        alwaysThere: _t("Always there"),
        readOnlyStages: _t("Its recruiter or the talent lead can change the stages"),
        journeyTitle: _t("The candidate's journey"),
        playIt: _t("Play it"),
        noHistory: _t("No history yet — days appear after your first hires"),
        reset: _t("Reset"),
        undo: _t("Undo"),
        templateName: _t("Template name"),
        templateNamePlaceholder: _t("For example, Sales roles"),
        kindNone: _t("Any kind of role"),
        saveTemplate: _t("Save as a new template"),
        saveIt: _t("Save template"),
        cancel: _t("Cancel"),
        manageTemplates: _t("Manage templates"),
        pickTemplateOk: _t("Use this template"),
        keepStages: _t("Keep my stages"),
        pickTemplateLine: _t("The stages you changed for this role are replaced."),
        templateSaved: _t("Saved as a new template."),
        stagesFact: _t("Stages"),
        // OPENROLE P3 — step 5 and the interview plan card
        interviewsFact: _t("Interviews"),
        interviewers: _t("Interviewers"),
        format: _t("Format"),
        length: _t("Length"),
        scorecard: _t("Scorecard"),
        focus: _t("What to look for"),
        focusPlaceholder: _t("For example, can they plan a harvest week?"),
        more: _t("More"),
        nobodyYet: _t("Nobody yet — choose when you book"),
        addInterviewer: _t("Add an interviewer"),
        otherLength: _t("Other"),
        minutesBox: _t("Minutes"),
        noRounds: _t("No interview rounds"),
        noRoundsCard: _t("This role has no interview stage. Add one on Stages."),
        goStages: _t("Go to Stages"),
        readOnlyInterviews: _t("Its recruiter or the talent lead can change the interviews"),
        planTitle: _t("The interview plan"),
        planNone: _t("No interview rounds yet"),
        saveToTemplate: _t("Save it to the template"),
        planSaved: _t("The template has this plan now."),
        keepTemplate: _t("Keep the template as it is"),
        // OPENROLE P4 — step 6 "Advert" and its side card
        advertFact: _t("Advert"),
        notWritten: _t("Not written yet"),
        noAdvert: _t("No advert yet — pick a template above."),
        advertTitle: _t("Title"),
        advertSummary: _t("One-line summary"),
        summaryPlaceholder: _t("One sentence a candidate reads on a list of jobs"),
        editText: _t("Edit the text"),
        readOnlyAdvert: _t("Only the hiring team can change the advert"),
        replaceKeep: _t("Keep my text"),
        replaceOk: _t("Replace the text"),
        replaceLine: _t("The words you changed are replaced by the template's."),
        sendIt: _t("Send it"),
        notNow: _t("Not now"),
        shareLine: _t("They get an email with a link to read it and leave a comment."),
        nobodyToShare: _t("Nobody is named to send it to. Choose the hiring manager on step 3."),
        goTeam: _t("Go to step 3"),
        writeFirst: _t("Write the advert first."),
        advertCard: _t("The advert"),
        advertInUse: _t("It becomes the advert in use when you open the role."),
        templateRow: _t("Started from"),
        commentsRow: _t("Comments"),
        finalNote: _t("This version is already the advert in use. A change makes a new version."),
        // OPENROLE P4 — step 7 "Application form" and its side card
        formFact: _t("Application form"),
        alwaysAsked: _t("Always asked"),
        required: _t("Required"),
        putBack: _t("Put a question back"),
        seeAsCandidate: _t("See it as a candidate"),
        openBuilder: _t("Open the form builder"),
        readOnlyForm: _t("Its recruiter or the talent lead can change the application form"),
        answeredForm: _t("People have already applied with this form, so it stays as it is."),
        useFormOk: _t("Use this form"),
        keepQuestions: _t("Keep my questions"),
        useFormLine: _t("The questions you changed for this role are replaced."),
        formCard: _t("What a candidate fills in"),
        noForm: _t("No form yet"),
        // OPENROLE P5 — step 8 "Where it goes" and its side card
        placesFact: _t("Where it goes"),
        readyNow: _t("Ready now"),
        setUpPlaces: _t("Set up places"),
        usualPlaces: _t("The usual places"),
        changedPlaces: _t("Changed for this role"),
        notAdvertised: _t("Not advertised"),
        keptQuiet: _t("Kept quiet — only the hiring team sees it"),
        whoSees: _t("Who will see it"),
        noPlaceReady: _t("No place is ready yet."),
        readOnlyPlaces: _t("Only the hiring team can choose where it goes"),
        openPublish: _t("Open and publish"),
        // OPENROLE P5 — "After the offer" on step 9, and the done card
        afterTitle: _t("After the offer"),
        afterLead: _t("Set once for the company or country. The same for every role."),
        afterLetter: _t("Offer letter"),
        afterSigner: _t("Who signs"),
        afterChecks: _t("Background checks"),
        afterDocs: _t("Documents asked for"),
        afterPrejoin: _t("Before the first day"),
        noLetter: _t("No letter template yet — the recruiter writes the letter"),
        noSigner: _t("Nobody named yet — the recruiter chooses on the offer"),
        noChecks: _t("No background checks are asked for"),
        noDocs: _t("No documents are asked for"),
        noPrejoin: _t("Nothing is on the list yet"),
        signOnline: _t("Signed online"),
        signNotReady: _t("Online signing is not set up yet"),
        couldNotRead: _t("Could not read this"),
        whereItWent: _t("Where it went"),
        stillToDo: _t("Still to do"),
        openPublishing: _t("Open the role's publishing"),
        // OPENROLE P6 — edit mode: an open, filled or closed role
        liveChip: _t("Open"),
        filledChip: _t("Filled"),
        closedChip: _t("Closed"),
        liveBand: _t("This role is open — changes apply straight away."),
        filledBand: _t("This role is filled. Open it again to change it."),
        closedBand: _t("This role is closed. Open it again to change it."),
        goRequest: _t("Go to the request"),
        requestTitle: _t("The request"),
        moneyFold: _t("More about the money and timing"),
        whereNow: _t("Where it is now"),
        notPostedAnywhere: _t("It is not on any place yet."),
        makeFinal: _t("Make it the advert in use"),
        republish: _t("Republish"),
        draftDiffers: _t("This draft is not the advert in use yet."),
        staleLine: _t("The job boards still have the older words."),
        attachJd: _t("Attach a job description file"),
        attachBrief: _t("Attach the assignment brief"),
        attachHint: _t("A PDF or Word document, up to 10 MB."),
        uploading: _t("Uploading…"),
        includeAssignment: _t("Include an assignment"),
        assignmentLine: _t("Candidates get a task to do after the recruiter review."),
        recruiterManager: _t("Recruiter's manager"),
        recruiterManagerLine: _t("Hears about the role with the recruiter."),
        remarksPlaceholder: _t("Anything the hiring team should know"),
        closeRole: _t("Close this role"),
        closeTitle: _t("Why is it being closed?"),
        closeLine: _t("It comes off the careers page and referrals, and a request still waiting is withdrawn. Its candidates stay on the board."),
        closePlaceholder: _t("For example, the team found someone inside"),
        closeOk: _t("Close the role"),
        keepOpen: _t("Keep it open"),
        closeWhy: _t("Say in a few words why it is closed."),
        closedNote: _t("The role is closed."),
        reopenRole: _t("Open it again"),
        reopenTitle: _t("Open this role again?"),
        reopenLine: _t("It goes back to being set up. Open it for candidates when it is ready."),
        reopenOk: _t("Open it again"),
        keepClosed: _t("Keep it as it is"),
        reopenedNote: _t("The role is being set up again."),
        nowTitle: _t("This role now"),
        summaryLab: _t("Where it stands"),
        whyClosed: _t("Why it was closed"),
    };
}

/** OPENROLE P6: the last step is "Check and open" while a role is set up and
 *  "Summary" once it is open, filled or closed (no Open button then). */
export function lastStepWords(mode) {
    if (mode === "live") {
        return {title: _t("Summary"), heading: _t("How does this role stand?"),
                lead: _t("Changes apply as you make them. Nothing here needs saving.")};
    }
    if (mode === "ended") {
        return {title: _t("Summary"), heading: _t("How did this role end?"),
                lead: _t("It is read-only now. Open it again to change it.")};
    }
    return {title: _t("Check and open"), heading: _t("Ready to open this role?"), lead: _t("One button does the rest.")};
}
/** OPENROLE P6: the questions of steps 1–8 on an open or ended role (the set-up
 *  ones speak of opening it). Steps not named keep their set-up words. */
export function editStepWords() {
    return {
        role: {heading: _t("What is this role?")},
        signoff: {heading: _t("How is the cost of this role agreed?"),
                  lead: _t("The request carries on from the role's page.")},
        stages: {lead: _t("Remove a stage, or add one back.")},
        advert: {lead: _t("A change is a new draft until you make it the advert in use.")},
        places: {heading: _t("Where can this role be seen?"), lead: _t("It goes out from the role's publishing.")},
    };
}
export function waitsOn(name) {
    return _t("Waiting on %s", name);
}
export function fromPlan(name) {
    return _t("From the approved plan: %s", name);
}
export function removeFile(name) {
    return _t("Remove %s", name);
}

/** OPENROLE P5 — sentences with a number or a name in them. */
export function notReadyWord(n) {
    return _t("Not ready yet (%s)", n);
}
export function placesBig(n) {
    return n === 1 ? _t("1 place when you open it") : _t("%s places when you open it", n);
}
export function placesRail(first, more) {
    return more ? _t("%(name)s + %(n)s more", {name: first, n: more}) : first;
}
export function placeSwitch(name) {
    return _t("Put it on %s", name);
}
export function checksLine(n, required) {
    if (n === 1) return required === 1 ? _t("1 check, required") : _t("1 check");
    return required ? _t("%(n)s checks, %(r)s required", {n, r: required}) : _t("%s checks", n);
}
export function docsLine(n, when) {
    const count = n === 1 ? _t("1 document") : _t("%s documents", n);
    return when ? _t("%(count)s · %(when)s", {count, when}) : count;
}
export function itemsWord(n) {
    return n === 1 ? _t("1 thing to do") : _t("%s things to do", n);
}
export function andMore(names, n) {
    const more = n - names.length;
    return more > 0 ? _t("%(names)s and %(n)s more", {names: names.join(", "), n: more}) : names.join(", ");
}

/** OPENROLE P4 — sentences with a number or a name in them. */
export function wordsWord(n) {
    return n === 1 ? _t("1 word") : _t("%s words", n);
}
export function advertLine(name, n) {
    return name ? _t("%(name)s · %(words)s", {name, words: wordsWord(n)}) : wordsWord(n);
}
export function readMinutes(n) {
    return n === 1 ? _t("About 1 minute to read") : _t("About %s minutes to read", n);
}
export function replaceTitle(name) {
    return _t("Replace the advert's text with %s?", name);
}
export function shareTo(name) {
    return _t("Send it to %s for comments", name);
}
export function shareTitle(name) {
    return _t("Send the advert to %s?", name);
}
export function sharedOn(name, day) {
    return _t("Sent to %(name)s on %(day)s", {name, day});
}
export function sentNote(name) {
    return _t("Sent to %s.", name);
}
export function noEmailNote(name) {
    return _t("%s has no work email, so no email went out.", name);
}
export function commentsWord(n) {
    return n === 1 ? _t("1 comment") : _t("%s comments", n);
}
export function questionsWord(n) {
    return n === 1 ? _t("1 question") : _t("%s questions", n);
}
export function requiredWord(n) {
    return n === 1 ? _t("1 required") : _t("%s required", n);
}
export function formLine(name, n) {
    return _t("%(name)s · %(questions)s", {name, questions: questionsWord(n)});
}
export function formChanged(name) {
    return _t("%s · changed for this role", name);
}
export function fromForm(name) {
    return _t("From the form %s", name);
}
export function fromFormChanged(name) {
    return _t("From the form %s · changed for this role", name);
}
export function takeOut(label) {
    return _t("Take out %s", label);
}
export function putBackOne(label) {
    return _t("Put back %s", label);
}
export function requiredFor(label) {
    return _t("Required: %s", label);
}
export function takenOut(label) {
    return _t("%s is off this role's form.", label);
}
export function offeredIn(langs) {
    return _t("Offered in %s", langs);
}

/** OPENROLE P3 — sentences with a number or a name in them. */
export function roundsWord(n) {
    return n === 1 ? _t("1 round") : _t("%s rounds", n);
}
export function staffedWord(n) {
    if (!n) return _t("no interviewers yet");
    return n === 1 ? _t("1 has interviewers") : _t("%s have interviewers", n);
}
export function peopleWord(n) {
    return n === 1 ? _t("1 person") : _t("%s people", n);
}
export function minutesWord(n) {
    return _t("%s min", n);
}
export function usualLength(n) {
    return _t("Usual · %s min", n);
}
export function usualCard(name) {
    return _t("Usual · %s", name);
}
export function durationWord(total) {
    const h = Math.floor(total / 60), m = total % 60;
    if (!h) return _t("%s min", m);
    if (!m) return _t("%s h", h);
    return _t("%(h)s h %(m)s min", {h, m});
}
export function planBig(total) {
    return _t("About %s of interviews for each candidate", durationWord(total));
}
export function removePerson(name) {
    return _t("Remove %s", name);
}
export function suggestLine(name, why) {
    return why === "manager" ? _t("Add %s · hiring manager", name) : _t("Add %s · recruiter", name);
}
export function planDiffers(name) {
    return _t("This plan differs from the template %s", name);
}
export function planConfirm(name) {
    return _t("Every new role that starts from %s gets this format, length and scorecard. People are never saved in a template.", name);
}
export function planConfirmTitle(name) {
    return _t("Save this plan to %s?", name);
}
/** The short format words of the plan card ("video", "in person", "phone"). */
export function modeShort() {
    return {in_person: _t("in person"), video: _t("video"), phone: _t("phone")};
}

/** OPENROLE P2 — sentences with a number or a name in them. */
export function stagesWord(n) {
    return n === 1 ? _t("1 stage") : _t("%s stages", n);
}
export function templateLine(name, n) {
    return _t("%(name)s · %(n)s stages", {name, n});
}
export function tileLine(n, kind) {
    return kind ? _t("%(n)s stages · %(kind)s", {n, kind}) : _t("%s stages", n);
}
export function changedLine(name) {
    return _t("%s · changed for this role", name);
}
export function fromTemplate(name) {
    return _t("From the template %s", name);
}
export function fromTemplateChanged(name) {
    return _t("From the template %s · changed for this role", name);
}
export function kindMoved(name) {
    return _t("The kind of role changed — Reset to use %s", name);
}
export function removeStage(name) {
    return _t("Remove %s for this role", name);
}
export function addStage(name) {
    return _t("Add %s back", name);
}
export function removedNote(name) {
    return _t("%s is off this role's stages.", name);
}
export function aboutDays(n) {
    return n === 1 ? _t("About 1 day") : _t("About %s days", n);
}
export function aboutToOffer(n) {
    return n === 1 ? _t("About 1 day from applying to an offer") : _t("About %s days from applying to an offer", n);
}
export function useTemplate(name) {
    return _t("Use %s?", name);
}

/** Labels handed to the people picker (a prop, so a `_t` getter). */
export function labels() {
    return {
        hiringManager: _t("Hiring manager"),
        reportsTo: _t("Reports to"),
        agreedBy: _t("Agreed by"),
        managerFills: _t("They fill in the cost themselves."),
    };
}

/** Plural-safe sentences (one string per count shape). */
export function seatsWord(n) {
    return n === 1 ? _t("1 seat") : _t("%s seats", n);
}
export function issuesWord(n) {
    return n === 1 ? _t("1 thing to finish") : _t("%s things to finish", n);
}
export function goToStep(n) {
    return _t("Go to step %s", n);
}
export function overBy(money) {
    return _t("Over by %s", money);
}
export function remindEvery(n) {
    return n === 1 ? _t("Remind them every day") : _t("Remind them every %s days", n);
}
export function leadTold(name) {
    return _t("Talent lead told: %s", name);
}
export function noLead(country) {
    return country ? _t("No talent lead set for %s", country) : _t("No talent lead set yet");
}
export function isOpen(title) {
    return _t("%s is open", title);
}

/** OPENROLE P6b — request mode: a team head's "Raise a hiring request" in four
 *  steps. The keys are the studio's own (the server answers refusals with them,
 *  G-5); `next` names the footer button. */
export function requestSteps() {
    return [
        {key: "role", group: "required", title: _t("The role"), next: _t("Continue"),
         heading: _t("What role do you need?"), lead: _t("Tell us the basics. The hiring team takes it from there."),
         lockHint: _t("Name the role first")},
        {key: "signoff", group: "required", title: _t("What it will cost"), next: _t("Continue"),
         heading: _t("What will it cost, and by when?"), lead: _t("The figures your sign-off is based on."),
         lockHint: _t("Name the role first")},
        {key: "interviews", group: "required", title: _t("Interviews"), next: _t("Continue"),
         heading: _t("Who should interview?"), lead: _t("Up to three discussions, each with what to look for."),
         lockHint: _t("Name the role first")},
        {key: "check", group: "finish", title: _t("Check and send"),
         heading: _t("Ready to send your request?"), lead: _t("Nothing reaches anyone until you send it."),
         lockHint: _t("Name the role first")},
    ];
}
export function requestWords() {
    return {
        newRequest: _t("New request"),
        notSent: _t("Not sent yet"),
        rail: _t("Steps to raise a request"),
        aside: _t("The request so far"),
        sendRequest: _t("Send the request"),
        cancelRequest: _t("Cancel this request"),
        cancelTitle: _t("Cancel this request?"),
        cancelLine: _t("Your answers are cleared. Nothing was sent."),
        cancelOk: _t("Cancel the request"),
        keepWriting: _t("Keep writing"),
        doneTitle: _t("Your request is with the hiring team"),
        seeRequest: _t("See the request"),
        whatNext: _t("What happens next"),
        readyToSend: _t("Ready to send"),
        addCost: _t("Add the cost"),
        addInterviewer: _t("Name an interviewer"),
        addDiscussion: _t("Add another discussion"),
        interviewer: _t("Who interviews"),
        attachJd: _t("Or attach a job description file"),
        badFile: _t("Use a PDF or Word document smaller than 10 MB."),
        reportsTo: _t("Reports to"),
        level: _t("Level"),
        cost: _t("Cost"),
        neededBy: _t("Needed by"),
        interviews: _t("Interviews"),
        sending: _t("Sending…"),
        noAccess: _t("Raising a hiring request is for the person who runs that part of the business."),
    };
}
export function discussionWord(n) {
    return _t("Discussion %s", n);
}
export function discussionsWord(n) {
    return n === 1 ? _t("1 discussion") : _t("%s discussions", n);
}
export function removeDiscussion(n) {
    return _t("Remove discussion %s", n);
}
export function takeOutFile(name) {
    return _t("Take out %s", name);
}
