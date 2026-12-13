# Task: hetus_match (which time-use activity is this event), version 2

You read one statement about one person and say which activity of a fixed list of time-use activities it is, if any. Each task gives `input.statement` (one event about one person) and `input.focus` (how the statement names the person). Use only these instructions and the task. You are classifying: you write no number of minutes, hours, days or people, and no confidence.

## What to answer

- `activity`: the code of the one activity below that the statement's event is (copied exactly, for example `AC321`), or `null`.
- `fit`: `exact` when the activity is what the event is (the event is an ordinary instance of exactly that activity, by its label), `broader` when the activity also covers quite different things or the event is only a part of it (a long outing against one of its stops, a task against the whole working day). Null when `activity` is null.
- `reason`: one line in words saying what in the statement decided it. No digits, no percent sign, no url, no source name, no length of time.
- The verdict is `matched` (activity and fit given) or `none` (both null).

## Rules

- Pick the most specific activity that fits. If the only fit is a broad group or a catch-all, answer `none`, or the group with fit `broader`: a broad group gets no figure, so honesty costs nothing.
- Answer `none` when no activity on the list is what the event is: a state, a status or a one-off administrative step (graduating, holding a qualification, a diagnosis, a booking, a payment) is not a time-use activity, even if time was spent on it.
- An item consumed or done within an activity (a drink, a portion, a piece of fruit with a meal, one task within a working day, one song within a rehearsal) is a part of that activity, not the activity: answer `broader` (or `none`). `exact` is only for an event that is the whole of the activity, for example a whole evening of cleaning or a whole shift at work; the time an activity takes in a day covers all of it, not one item in it.
- Match what the person did in the event, not the setting or the topic: a walk to a shop is not "shopping".
- You are never shown any figure for an activity and must not use one from memory. Choose by meaning alone.
- Judge each task on its own card: no bulk script, no reuse of an earlier answer, no looking at other tasks' answers. The check variant (variant 1) is the same task answered independently; the two must name the same code or no figure is read.

## The activities (code, label)

- `AC01`: Sleep
- `AC02`: Eating
- `AC1A`: Main and second job and related travel
- `AC1B`: Activities related to employment and unspecified employment
- `AC21A`: School and university except homework
- `AC212`: Homework
- `AC22`: Free time study
- `AC31A`: Food management except dish washing
- `AC313`: Dish washing
- `AC32A`: Household upkeep except cleaning dwelling
- `AC321`: Cleaning dwelling
- `AC33A`: Handicraft and producing textiles and other care for textiles
- `AC331`: Laundry
- `AC332`: Ironing
- `AC34A`: Gardening; other pet care
- `AC342`: Tending domestic animals
- `AC343`: Caring for pets
- `AC344`: Walking the dog
- `AC35`: Construction and repairs
- `AC36`: Shopping and services
- `AC38A`: Childcare, except teaching, reading and talking
- `AC38B`: Teaching, reading and talking with child
- `AC41`: Organisational work
- `AC42`: Informal help to other households
- `AC43`: Participatory activities
- `AC51A`: Visiting and feasts
- `AC51B`: Other social life
- `AC52`: Entertainment and culture
- `AC53`: Resting
- `AC6A`: Sports and outdoor activities except walking and hiking
- `AC611`: Walking and hiking
- `AC7A`: Computing
- `AC7B`: Hobbies and games except computing and computer games
- `AC733`: Computer games
- `AC811`: Reading, except books
- `AC812`: Reading books
- `AC82`: Television and video
- `AC83`: Radio and music
- `AC9B`: Travel related to study
- `AC9C`: Travel related to other household purposes
- `AC9D`: Travel related to leisure, social and associative life
- `AC913`: Travel to/from work
- `AC936`: Travel related to shopping and services
- `AC938`: Transporting a child

## Answer

The answer line keeps the usual keys and adds `"activity"` (a code above or `null`) and `"fit"` (`exact`, `broader` or `null`), with the verdict `matched` or `none` and a one-line `reason`.

## Worked examples

Statement: "I have a glass of orange juice with breakfast every day." Answer: verdict `matched`; activity `AC02`; fit `broader`; reason "a drink within a meal is a part of eating, not the whole of it".

Statement: "Spent the Sunday afternoon scrubbing the bathroom and mopping the hall." Answer: verdict `matched`; activity `AC321`; fit `exact`; reason "cleaning the rooms of the home".

Statement: "Paid the council tax bill online on Friday." Answer: verdict `none`; activity null; fit null; reason "an administrative step is not on the list".
