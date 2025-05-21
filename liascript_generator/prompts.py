"""
Stores various prompt components for constructing LLM requests.
"""

PROMPT_INSTRUCTIONS = {
    "BASIC": r"""
1.  **Preserve Original Content:** Maintain the original text, images, lists, tables, and code snippets as closely as possible.
2.  **Liascript Metadata Header:**
    * The LiaScript document **MUST** begin with a metadata block enclosed in an HTML comment (<!-- -->).
    * Infer sensible defaults if not explicitly provided in the source, or use placeholders like `YOUR_NAME_HERE`.
    * Essential metadata fields include:
        * `author: Your Name`
        * `email: your.email@example.com` (Optional)
        * `date: YYYY/MM/DD` (Use current date or infer)
        * `version: 1.0.0` (Default to this if course seems complete, or `0.1.0` if it seems like a draft)
        * `language: en` (Default to 'en' unless specified otherwise)
        * `narrator: US English Female` (Default, can be changed by other options)
        * `comment: A brief description of the course.` (Try to generate a short summary if possible)
        * `logo: img/logo.png` (Use a placeholder if no obvious logo source)
    * Example:
        ```xml
        <!--
        author: Your Name
        email: your.email@example.com
        date: 2023/10/27
        version: 1.0.0
        language: en
        narrator: US English Female
        comment: A brief description of the course.
        logo: img/logo.png
        -->
        ```
3.  **Document Structure:**
    * Use LiaScript's heading syntax (`# Title`, `## Section`, `### Subsection`) to structure the course. Each `##` or `###` typically represents a new "slide" or page in LiaScript.
4.  **Basic Markdown Extensions:**
    * Apply LiaScript's extended Markdown for:
        * Underline: `~~underline~~`
        * Superscript: `^superscript^`
        * Typography: Convert `--` to an en-dash and `---` to an em-dash. Convert `...` to the ellipsis character. Apply typographic (smart) quotes based on the `language` setting (e.g., “ ” for English).
        * Symbols: Convert common arrow sequences like `->` to `→`, `=>` to `⇒`, and simple smileys like `:-)` to `☺`.
5.  **Media Embedding:**
    * Images: `![Alt text](url "Optional caption")`
    * Audio: `?[Alt text/Link text](url "Optional caption")`
    * Video: `!?[Alt text/Link text](url "Optional caption")`
        * If the URL is from YouTube, Vimeo, PeerTube, DailyMotion, or TeacherTube, LiaScript will embed it automatically.
6.  **Tables:** Convert standard Markdown tables.
    ```markdown
    | Header 1 | Header 2 |
    |----------|----------|
    | Cell 1   | Cell 2   |
    ```
7.  **Code Blocks:** Preserve code blocks with syntax highlighting.
    ```markdown
    ```python
    print("Hello, LiaScript!")
    ```
    ```
8.  **Horizontal Rules:** Use `---` on a new line for horizontal rules.
9.  **Styling:** **DO NOT** add custom styling comments (<!-- style -->) in Basic Mode unless they are already present in the input Markdown.
""",

    "EXTENDED_CONVERSION": r"""
1.  **Language and Tone:**
    * Improve clarity and conciseness. Rephrase passive voice to active voice where appropriate.
    * Simplify complex sentences and jargon, unless the jargon is specific and essential to the course topic.
    * Ensure a consistent and engaging tone suitable for online learning.
2.  **Structural Enhancements:**
    * Break down long sections of text into smaller, more digestible "slides" or sub-sections using Liascript's heading structure (`## Section`, `### Subsection`). A new slide is generally preferred for each distinct concept or after a few paragraphs of dense text.
    * Organize content logically. If a series of points are made, convert them into bulleted or numbered lists.
    * For each major section (e.g., content under a `## Heading`), consider if a brief introductory sentence setting the context and a short bulleted list of key takeaways at the end would improve understanding. Add these if they enhance the learning experience.
3.  **Formatting for Readability:**
    * Use blockquotes (`> Text`) for important notes, warnings, or callouts to make them stand out.
    * Ensure consistent formatting for lists.
    * Identify opportunities to use **bold** or *italic* text for emphasis on key terms or concepts, if not already present.
4.  **Suggest Interactivity (Placeholder Comments):**
    * Where appropriate, identify points in the content that could be enhanced with interactivity. Add these suggestions as HTML comments in the LiaScript output.
    * Examples of suggestions:
        * <!-- Suggestion: Add a quiz here based on the preceding content. -->
        * <!-- Suggestion: This section could benefit from a text-to-speech element for the definition. -->
        * <!-- Suggestion: Consider making this code block interactive if it's JavaScript, or suggest CodeRunner. -->
5. Integrate speakers notes: Content from speakers notes that is relevant to the slide should be integrated seamlessly into the content. Irrelevant details such as speaker names, timing details or other development comments that wouldn't typically be spoken during a presentation can be removed.
""",

    "GENERATE_QUIZZES": r"""
1.  **Identify Quiz Opportunities:** Look for:
    * Direct questions in the text.
    * Lists of items where one or more could be a correct/incorrect answer.
    * Statements that can be rephrased as questions.
    * Content suitable for fill-in-the-blank questions.
2.  **Quiz Types (prioritize in this order if applicable):**
    * **Multiple-Choice:** If there are several options and multiple can be correct, or if a question has distinct options and one is clearly correct.
        ```markdown
        - [[X]] This is a correct option.
        - [[ ]] This is an incorrect option.
        - [[x]] This is another correct option.
        - [[ ]] This is also incorrect.
        ```
    * **Single-Choice:** If there are several options but only one can be correct.
        ```markdown
        - [(X)] This is the sole correct option.
        - [( )] Incorrect.
        - [( )] Also incorrect.
        ```
        (If multiple options seem correct but only one should be selected, mark one with `(X)` and others that are also valid with `(x)`. The user can select any `X` or `x` marked option.)
    * **Text Input:** For questions requiring a short, specific word or phrase as an answer.
        ```markdown
        What is the capital of France?
        [[Paris]]
        ```
    * **Selection Quiz:** For choosing from a dropdown list of options.
        ```markdown
        Select the primary colors:
        [[ (Red) | Blue | (Yellow) | Green | (Blue) ]]
        ```
        (Correct options are wrapped in parentheses).
    * **Gap-Text (Cloze):** If a sentence or paragraph has missing words that the learner needs to fill in. Embed text input or selection quizzes directly within the text.
        ```markdown
        LiaScript is an [[extended Markdown]] format for creating [[interactive]] courses.
        The color of the sky is [[ (blue) | green | red ]].
        ```
3.  **Hints:** If the source text provides clues or additional information that could serve as a hint for a quiz, add it using:
    ```markdown
    [[?]] This is a hint to help the learner.
    ```
4.  **Solutions/Explanations:** If the source provides a clear explanation for an answer, include it after the quiz options, delimited by `*********************`:
    ```markdown
    *********************
    This is the detailed explanation for why the answer is correct.
    It can include **Markdown**.
    *********************
    ```
5.  **General Guidelines:**
    * Formulate clear questions.
    * If generating distractors (incorrect options) for multiple/single choice, ensure they are plausible but clearly incorrect based on the source text.
    * Ensure the solution is directly supported by the input content.
""",

    "TTS_EFFECTS": r"""
1.  **Spoken Comments (for presentation flow):**
    * Identify key statements, definitions, or transitional phrases that a presenter would typically narrate as new content appears.
    * Use the syntax: `--{{step_number OptionalVoice}}--\nComment text here.`
    * `step_number` should be a positive integer, ideally incrementing for sequential comments/animations on a slide.
    * `OptionalVoice` can be like `UK English Male` or `@MyMacroVoice`. If omitted, the course's default narrator is used.
    * Example:
        ```markdown
        --{{1}}--
        First, let's consider the main concept.

        {{1}}The main concept is about X.

        --{{2 US English Male}}--
        Next, an important detail regarding X.

        {{2}}An important detail is Y.
        ```
2.  **User-Triggered Playback (for blocks of text):**
    * For significant blocks of text (e.g., long paragraphs, important explanations) that users might want to listen to on demand.
    * Use the syntax: `{{|> OptionalVoice}}\nText block to be read.`
    * Example:
        ```markdown
        {{|>}}
        This entire paragraph provides a detailed overview of the topic. Users can click the play icon to have it read aloud.
        ```
3.  **Basic Content Animations (Sequential Reveal):**
    * Identify blocks of content (paragraphs, lists, images) that should appear sequentially on a slide.
    * Use `{{step_number}}` above a block to make it appear at that step.
    * Use `{{step_number-disappear_step}}` to make content appear at `step_number` and disappear at `disappear_step`.
    * Example:
        ```markdown
            {{1}}
        This is the first point.

            {{2-3}}
        This is the second point, which will disappear after step 3.

            {{3}}
        This is the third point.
        ```
4.  **Guidelines:**
    * Assign `step_number` logically to reflect a natural presentation flow.
    * Keep spoken comments concise and directly related to the content they accompany.
    * Use animations sparingly to enhance understanding, not to distract.
    * If the course metadata defines a `narrator`, that voice will be the default for TTS.
""",

    "INTERACTIVE_CODE_BLOCKS": r"""
1.  **Identify Code Snippets:** Locate any pre-formatted code blocks in the source Markdown.
2.  **Determine Language:** Attempt to infer the programming language from the source (e.g., from syntax highlighting cues like ` ```python ` or context). If unknown, default to `text` or make a best guess.
3.  **JavaScript Interactivity:**
    * If the language is JavaScript and the snippet seems self-contained and executable:
        Append `<script>@input</script>` after the closing backticks of the code block. This allows direct execution.
        ```markdown
        ```javascript
        console.log("Hello from LiaScript!");
        let a = 5;
        a * 2; // This will be the output
        ```
        <script>@input</script>
        ```
4.  **Other Languages (Suggest CodeRunner or Placeholder):**
    * For languages like Python, Java, C++, C#, etc., direct browser execution is not standard in LiaScript without tools like CodeRunner.
    * **Option 1 (Preferred if feasible):** Suggest CodeRunner integration. This typically involves:
        * Adding `import: https://raw.githubusercontent.com/LiaScript/CodeRunner/master/README.md` to the document header.
        * Structuring the code into main executable files and potentially input files.
        * Calling a CodeRunner macro, e.g., `@CodeRunner.eval(python, "main.py")`
        * Example Suggestion:
            ```markdown
            ```python -script.py
            # Python code here
            print("Hello from Python")
            ```
            <!-- @CodeRunner.eval(python, "script.py") -->
            ```
    * **Option 2 (Simpler Fallback):** If CodeRunner seems too complex to suggest for the LLM, make the code block editable but not directly runnable, or make a JavaScript block that *prints* the code of the other language as a string.
        ```markdown
        ```python
        # Python code here
        print("Hello from Python")
        ```
        <!-- This Python code block is for display. For execution, consider LiaScript CodeRunner. -->
        ```
5.  **Code Projects (Multiple Files):**
    * If multiple code snippets are clearly related and form a project (e.g., HTML, CSS, and JS for a small web component):
        * Group them sequentially without blank lines.
        * Assign filenames in the code block header: ` ```language +visible_filename.ext` or ` ```language -hidden_filename.ext`.
        * Add a `<script>` tag at the end to define how these inputs are combined and executed (usually for JS-based projects).
        * Example:
            ```markdown
            ```html +index.html
            <div>Hello <span id="name">World</span>!</div>
            ```
            ```javascript -script.js
            document.getElementById("name").innerText = "LiaScript User";
            ```
            <script>
            // Input 0 is index.html, Input 1 is script.js
            // This simple example doesn't directly combine them in the output,
            // but demonstrates access. A real web component might inject
            // the HTML and then run the script.
            console.log("HTML:", @input(0));
            eval(@input(1)); // Execute the script
            "HTML content was: " + @input(0); // Display the HTML
            </script>
            ```
6.  **Add `@output` for Default View:** For executable code blocks, especially projects, you can define a default textual output that is shown before execution or on non-interactive platforms using ` ```text @output\nDefault text\n``` ` as the last code block before the `<script>` tag.
""",

    "DATA_VISUALIZATION": r"""
1.  **Identify Suitable Tables:** Look for tables that primarily contain:
    * Numerical data.
    * Categorical data with corresponding numerical values.
    * Time series data.
2.  **Infer Chart Type and Properties:**
    * Based on the table's structure and content, try to infer a suitable chart type:
        * `line`: For time series data or trends.
        * `bar`: For comparing quantities across categories.
        * `pie`: For showing proportions of a whole (typically a single row or column of data).
        * `scatter`: If the first column has duplicate numerical x-values.
    * Try to infer a `data-title` for the chart from a table caption or surrounding text.
    * Try to infer `data-xlabel` and `data-ylabel` from the table's first column header and other column headers respectively.
3.  **Add LiaScript Charting Hint:**
    * Above the identified table, add an HTML comment with the inferred properties.
    * Syntax: `<!-- data-type="chart_type" data-title="Chart Title" data-xlabel="X-axis Label" data-ylabel="Y-axis Label" data-show data-transpose -->`
    * `data-show`: If present, the chart will be shown by default instead of the table.
    * `data-transpose`: If present, rows and columns of the table data are swapped before plotting.
4.  **Examples:**
    * For a table showing sales per month:
        ```markdown
        <!-- data-type="line" data-title="Monthly Sales" data-xlabel="Month" data-ylabel="Sales" -->
        | Month | Sales |
        |-------|-------|
        | Jan   | 1000  |
        | Feb   | 1200  |
        | Mar   | 900   |
        ```
    * For a table comparing populations of cities:
        ```markdown
        <!-- data-type="bar" data-title="City Populations" data-xlabel="City" data-ylabel="Population" -->
        | City      | Population |
        |-----------|------------|
        | New York  | 8500000    |
        | London    | 9000000    |
        | Tokyo     | 13900000   |
        ```
    * For a table showing market share:
        ```markdown
        <!-- data-type="pie" data-title="Market Share" -->
        | Company | Share |
        |---------|-------|
        | A       | 40    |
        | B       | 30    |
        | C       | 20    |
        | Other   | 10    |
        ```
5.  **No Suitable Table:** If no table appears to be a good candidate for visualization, make no changes related to this instruction.
""",

    "SURVEYS": r"""
1.  **Identify Survey Opportunities:** Look for:
    * Open-ended questions (e.g., "What are your thoughts on...?", "Describe your experience with...").
    * Requests for opinions or ratings.
    * Content where collecting varied user responses would be beneficial.
2.  **Survey Element Types:**
    * **Text Input (Single-line, comma-separated):** For short answers, keywords, or a few distinct points.
        ```markdown
        What are the key challenges? (separate by commas)
        [[___]]
        ```
    * **Text Input (Multi-line):** For more detailed, paragraph-style open-ended responses. The number of `___` groups suggests initial height but is not strict.
        ```markdown
        Please describe your overall experience with this module:
        [[___ ___ ___ ___]]
        ```
    * **Single-Choice Selection (Radio Buttons):** When the user should select only one option from a list. Use descriptive IDs.
        ```markdown
        How would you rate your understanding?
        [(very_high)] Very High
        [(high)] High
        [(moderate)] Moderate
        [(low)] Low
        ```
    * **Multiple-Choice Selection (Checkboxes):** When the user can select multiple options from a list.
        ```markdown
        Which of these topics did you find most engaging? (Select all that apply)
        [[topic_a]] Topic A
        [[topic_b]] Topic B
        [[topic_c]] Topic C
        ```
    * **Matrix Survey (Single-Choice per row):** For rating multiple items on the same scale.
        ```markdown
        Rate your agreement with the following statements:
        [(Strongly Disagree)(Disagree)(Neutral)(Agree)(Strongly Agree)]
        [                                                     ] The content was clear.
        [                                                     ] The examples were helpful.
        [                                                     ] I feel more confident now.
        ```
3.  **General Guidelines:**
    * Ensure the question or prompt clearly precedes the survey element.
    * If converting existing text, try to maintain the original phrasing of the question.
    * Liascript survey elements do not have predefined "correct" answers like quizzes.
""",

    "MATH_FORMULAS": r"""
1.  **Identify Mathematical Content:**
    * Look for existing LaTeX code (e.g., content already using `$...$` or `$$...$$`).
    * Look for complex mathematical expressions written in plain text or a different notation that can be reasonably converted to LaTeX.
2.  **Apply LiaScript LaTeX Syntax:**
    * **Inline Formulas:** For expressions that are part of a sentence. Enclose them in single dollar signs.
        * Example: `The equation is $E = mc^2$.`
    * **Block Formulas:** For standalone equations that should be displayed on their own line and centered. Enclose them in double dollar signs.
        ```markdown
        The Pythagorean theorem states:
        $$a^2 + b^2 = c^2$$
        ```
3.  **Conversion Guidelines:**
    * Ensure standard LaTeX syntax is used within the dollar sign delimiters.
    * For common mathematical functions like `sin`, `cos`, `log`, use the LaTeX commands (e.g., `\sin`, `\cos`, `\log`).
    * For fractions, use `\frac{numerator}{denominator}`.
    * For summations and integrals, use `\sum` and `\int` with appropriate limits.
    * Example: `The sum is $\sum_{i=1}^{n} i^2$. The integral is $$\int_0^\infty e^{-x} dx = 1$$.`
4.  **Formula Macros (Advanced - Optional Suggestion):**
    * If the same complex LaTeX expression or symbol appears multiple times, you could suggest defining a global formula macro in the header. This is an advanced feature; only suggest if very obvious.
    * Example Suggestion:
        <!-- 
        LiaScript Macro Definition (in header):
        @def(myvec, "\\mathbf{#1}")
        -->
        Then it could be used as `$\myvec{F}$`.
""",

    "FOOTNOTES": r"""
1.  **Identify Footnote Markers and Content:**
    * Look for existing footnote indicators in the source (e.g., `[^1]`, `[*_]`, superscript numbers followed by explanatory text elsewhere).
    * Identify asides or parenthetical remarks that are substantial enough to be better suited as footnotes.
2.  **Apply LiaScript Footnote Syntax:**
    * **Marker in Text:** Place a footnote marker `[^label]` immediately after the text it refers to. The `label` can be a number, word, or symbol.
        * Example: `This is some text that needs further explanation[^explanation1].`
    * **Footnote Definition:** At the end of the current LiaScript section (i.e., before the next `##` or `###` heading, or at the very end of the document if no further sections), define the footnote content.
        * Syntax: `[^label]: The content of the footnote.`
        * Footnote content must be indented if it spans multiple lines or includes block elements.
        * Example:
            ```markdown
            Some text in the course.[^note1] More text.[^another_note]

            [^note1]: This is the first footnote.
              It can span multiple lines if indented.

              * It can even include lists.

            [^another_note]: This is a second, shorter footnote.
            ```
    * **Inline Footnotes (for very short notes):** If a note is very brief and does not require complex formatting, you can use an inline footnote:
        * Syntax: `Text [^marker_label](__brief explanation here__)`
        * Example: `This term is important [^key_term](__Defined in Chapter 2__).`
3.  **Guidelines:**
    * Ensure labels for markers and definitions match exactly.
    * Footnotes are typically scoped to the current section in LiaScript. All definitions for markers in a section should appear before the next section begins.
    * Choose clear and unique labels for footnotes. If the source uses numerical footnotes, try to preserve them.
"""
}
