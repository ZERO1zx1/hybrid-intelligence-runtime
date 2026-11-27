use std::io::{self, Read};
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut input = String::new();
    io::stdin().take(32769).read_to_string(&mut input)?;
    if input.len() > 32768 {
        return Err("request too large".into());
    }
    let values: Vec<i64> = serde_json::from_str(&input)?;
    let sum = values
        .into_iter()
        .try_fold(0_i64, i64::checked_add)
        .ok_or("integer overflow")?;
    println!("{sum}");
    Ok(())
}
