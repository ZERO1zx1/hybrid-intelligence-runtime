"""Separate source-backed checks against snapshots of this Work project."""
import json
from pathlib import Path

def cases():
    root=Path(".")
    files={name:(root/name).read_text() for name in
           ("Cargo.toml","adaptive.py","src/main.rs","bootstrap.sh","models.json","v102-build.log")}
    model_text=files["models.json"]
    return [
        ("repo-deps","dependencies",{"text":files["Cargo.toml"]},["axum","clap","reqwest","serde","serde_json","sysinfo","tokio","tracing","tracing-subscriber"]),
        ("repo-router-symbols","ast",{"text":files["adaptive.py"]},["budget","contract","deterministic","prompt","route","validate"]),
        ("repo-gateway-bind","search",{"text":files["src/main.rs"],"needle":'bind(("127.0.0.1"'},[98]),
        ("repo-gateway-shutdown","search",{"text":files["src/main.rs"],"needle":"child.kill().await?"},[124]),
        ("repo-backend-port","search",{"text":files["src/main.rs"],"needle":"default_value_t = 18095"},[14]),
        ("repo-bootstrap-hash","hash",{"text":files["bootstrap.sh"]},"c2f662dab5e2295dc37b24d04ba9f2ddff87b82c6aadeca81f839470fc550576"),
        ("repo-engine-pin","json",{"text":model_text,"keys":["engine_revision"]},{"engine_revision":"a07831a0081f00077b3cf676514c45e34167126c"}),
        ("repo-rust-build-errors","logs",{"text":files["v102-build.log"]},[]),
        ("repo-inference-health-timeout","search",{"text":files["src/main.rs"],"needle":"timeout(Duration::from_secs(2))"},[53]),
        ("repo-model-sha-presence","search",{"text":model_text,"needle":"7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5"},[12]),
    ]

if __name__=="__main__":
    for ident,op,data,gold in cases():
        print(json.dumps({"request":dict(id=ident,op=op,data=data),"gold":gold}))
