use csv::ReaderBuilder;
use std::fs;

const FILENAME: &str = "story.csv";
const FIRST_TAG: &str = "BEGINNING";

struct Choice { tag: String, text: String }
struct Sentence { text: String, health: i32, options: Vec<Choice> }

// CoCo: retain one scene at a time. Reopening the external CSV avoids keeping
// its entire contents, a HashMap and a second copy of every string in RAM.
fn scene(tag: &str) -> Option<Sentence> {
    let file = fs::File::open(FILENAME).unwrap_or_else(|_| panic!("Cannot open STORY.CSV"));
    let mut reader = ReaderBuilder::new().delimiter(b';').buffer_capacity(256).from_reader(file);
    let mut found: Option<Sentence> = None;
    for row in reader.records() {
        let row = row.unwrap_or_else(|_| panic!("Invalid STORY.CSV record"));
        let kind = row.get(0).unwrap_or("").trim();
        if kind == "SITUATION" {
            if found.is_some() { break; }
            if row.get(1).unwrap_or("").trim() == tag {
                found = Some(Sentence {
                    text: row.get(2).unwrap_or("").trim().to_string(),
                    health: row.get(3).unwrap_or("").trim().parse().unwrap_or(0),
                    options: Vec::new(),
                });
            }
        } else if kind == "OPTION" {
            if let Some(ref mut sentence) = found {
                sentence.options.push(Choice {
                    tag: row.get(1).unwrap_or("").trim().to_string(),
                    text: row.get(2).unwrap_or("").trim().to_string(),
                });
            }
        }
    }
    found
}

fn main() {
    let mut health = 100;
    let mut current_tag = FIRST_TAG.to_string();
    loop {
        println!("You have {}% of health", health);
        let data = match scene(&current_tag) { Some(data) => data, None => break };
        println!("{}", data.text);
        for (idx, option) in data.options.iter().enumerate() {
            println!("[{}]{}", idx, option.text);
        }
        let mut selection = String::new();
        let read = std::io::stdin().read_line(&mut selection).unwrap_or_else(|_| panic!("Cannot read keyboard"));
        if read == 0 { break; }
        let selected = selection.trim().parse().unwrap_or(99);
        if let Some(option) = data.options.get(selected) {
            current_tag = option.tag.clone();
        } else {
            println!("Not a valid option");
        }
        // Preserve upstream story semantics, including invalid LIFE -> zero.
        health += data.health;
        println!("");
        if health <= 0 { println!("You're DEAD :("); break; }
    }
}
