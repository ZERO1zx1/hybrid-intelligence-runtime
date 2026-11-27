use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::{fs::File, io, path::Path};

fn model_manifest() -> Value {
    serde_json::from_str(include_str!("../models.json")).expect("valid embedded model manifest")
}

pub struct ModelCatalog {
    manifest: Value,
    active: String,
    verified: bool,
}

impl ModelCatalog {
    pub fn inspect(path: &Path) -> Result<Self, Box<dyn std::error::Error + Send + Sync>> {
        let manifest = model_manifest();
        let active = path
            .file_name()
            .ok_or("model has no filename")?
            .to_string_lossy()
            .into_owned();
        let mut file = File::open(path)?;
        let metadata = file.metadata()?;
        if !metadata.is_file() {
            return Err("model must be a regular file".into());
        }
        let registered = manifest["models"].as_array().expect("models array");
        let verified = if let Some(entry) = registered.iter().find(|entry| entry["file"] == active)
        {
            if Some(metadata.len()) != entry["bytes"].as_u64() {
                return Err("registered model size mismatch".into());
            }
            let mut digest = Sha256::new();
            io::copy(&mut file, &mut digest)?;
            if entry["sha256"] != format!("{:x}", digest.finalize()) {
                return Err("registered model checksum mismatch".into());
            }
            true
        } else {
            false
        };
        Ok(Self {
            manifest,
            active,
            verified,
        })
    }

    pub fn active(&self) -> &str {
        &self.active
    }

    pub fn snapshot(&self) -> Value {
        json!({
            "manifest": self.manifest,
            "configured_model": self.active,
            "configured_model_provenance_verified": self.verified,
            "automatic_adapter_activation": false
        })
    }
}

pub fn training_gate() -> Value {
    json!({
        "source": "training/gate.json",
        "activation": "disabled",
        "gate": serde_json::from_str::<Value>(include_str!("../training/gate.json")).expect("valid training gate")
    })
}

pub fn benchmark_summary() -> Value {
    let measurements: Value = serde_json::from_str(include_str!("../v102-metrics.json"))
        .expect("valid benchmark metrics");
    let deterministic = &measurements["B"];
    json!({"source": "v102-metrics.json", "historical": true, "deterministic": {
        "tasks": deterministic["tasks"], "correct": deterministic["correct"],
        "silent_errors": deterministic["silent_errors"], "routes": deterministic["routed"]
    }})
}
