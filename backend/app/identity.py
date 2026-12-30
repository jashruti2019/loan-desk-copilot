"""Identity check (policy R5): do the form, slip and statement belong to the same person?

Plain code, no AI. Names are compared ignoring case and extra spaces; a name
matches if every word of the shorter name appears in the longer one. The
slip's account last 4 digits must equal the statement account's last 4.
"""


def name_words(name: str) -> list[str]:
    return name.casefold().replace(".", " ").split()


def names_match(a: str, b: str) -> bool:
    """'Meera S Joshi' matches 'MEERA  JOSHI'; 'Meera Joshi' does not match 'Rahul Verma'."""
    words_a, words_b = name_words(a), name_words(b)
    if not words_a or not words_b:
        return False
    shorter, longer = sorted([words_a, words_b], key=len)
    return all(w in longer for w in shorter)


def check_identity(form_name: str, slip_name: str | None, statement_name: str | None,
                   slip_last4: str | None, statement_account: str | None) -> list[str]:
    """Return a list of problems. An empty list means the documents belong together."""
    problems = []
    for document, name in (("salary slip", slip_name), ("bank statement", statement_name)):
        if not name:
            problems.append(f"The name on the {document} could not be read.")
        elif not names_match(form_name, name):
            problems.append(f"The name on the {document} ({name}) does not match the application form ({form_name}).")
    if not slip_last4 or not statement_account:
        problems.append("The bank account digits could not be read on both the salary slip and the statement.")
    elif statement_account[-4:] != slip_last4:
        problems.append(f"The salary slip account ends in {slip_last4} but the statement account ends in "
                        f"{statement_account[-4:]}.")
    return problems
