#![no_std]
use soroban_sdk::{contract, contractimpl, contracttype, Address, BytesN, Env};

#[contracttype]
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum State { Pending, Approved, Revoked }

#[contracttype]
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Proposal {
    pub evidence: BytesN<32>,
    pub recipient: Address,
    pub stroops: i128,
    pub expires: u32,
    pub state: State,
}

#[contracttype]
#[derive(Clone)]
enum Key { Operator, Reviewer, Limit, Next, Proposal(u64) }

#[contract]
pub struct Approval;

#[contractimpl]
impl Approval {
    // Constructor runs atomically on deployment; no publicly callable initializer.
    pub fn __constructor(env: Env, operator: Address, reviewer: Address, limit: i128) {
        assert!(operator != reviewer && limit > 0, "invalid roles or limit");
        operator.require_auth();
        // Designation is not consent or authorization; reviewer must explicitly sign approve/revoke.
        let s = env.storage().instance();
        s.set(&Key::Operator, &operator);
        s.set(&Key::Reviewer, &reviewer);
        s.set(&Key::Limit, &limit);
        s.set(&Key::Next, &0u64);
    }

    // Only records a proposal; never invokes a token or payment contract.
    pub fn propose(env: Env, evidence: BytesN<32>, recipient: Address, stroops: i128, expires: u32) -> u64 {
        let s = env.storage().instance();
        let operator: Address = s.get(&Key::Operator).unwrap();
        operator.require_auth();
        let limit: i128 = s.get(&Key::Limit).unwrap();
        let now = env.ledger().sequence();
        assert!(stroops > 0 && stroops <= limit, "outside amount cap");
        assert!(expires > now && expires - now <= 17280, "invalid expiry");
        let id: u64 = s.get(&Key::Next).unwrap();
        s.set(&Key::Next, &id.checked_add(1).unwrap());
        // Instance storage is deliberately bounded for demonstration.
        assert!(id < 100, "demo capacity reached");
        s.set(&Key::Proposal(id), &Proposal { evidence, recipient, stroops, expires, state: State::Pending });
        id
    }

    pub fn approve(env: Env, id: u64) {
        let s = env.storage().instance();
        let reviewer: Address = s.get(&Key::Reviewer).unwrap();
        reviewer.require_auth();
        let mut p: Proposal = s.get(&Key::Proposal(id)).unwrap();
        assert!(p.state == State::Pending && env.ledger().sequence() < p.expires, "not approvable");
        p.state = State::Approved;
        s.set(&Key::Proposal(id), &p);
    }

    pub fn revoke(env: Env, id: u64) {
        let s = env.storage().instance();
        let reviewer: Address = s.get(&Key::Reviewer).unwrap();
        reviewer.require_auth();
        let mut p: Proposal = s.get(&Key::Proposal(id)).unwrap();
        assert!(p.state != State::Revoked, "already revoked");
        p.state = State::Revoked;
        s.set(&Key::Proposal(id), &p);
    }

    pub fn get(env: Env, id: u64) -> Proposal {
        env.storage().instance().get(&Key::Proposal(id)).unwrap()
    }

    // A read-only attestation, NOT a single-use spending authorization.
    pub fn is_active(env: Env, id: u64) -> bool {
        let p = Self::get(env.clone(), id);
        p.state == State::Approved && env.ledger().sequence() < p.expires
    }
}

#[cfg(test)]
mod test {
    use super::*;
    use soroban_sdk::testutils::{Address as _, Ledger};
    fn setup() -> (Env, Address) {
        let env=Env::default();
        env.mock_all_auths();
        env.ledger().with_mut(|l| l.sequence_number=100);
        let a=Address::generate(&env);
        let b=Address::generate(&env);
        let id=env.register(Approval,(&a,&b,1000i128));
        (env,id)
    }
    fn proposal(env:&Env, id:&Address) -> u64 {
        ApprovalClient::new(env,id).propose(&BytesN::from_array(env,&[7;32]),&Address::generate(env),&500,&110)
    }
    #[test] fn lifecycle() {
        let (e,id)=setup(); let c=ApprovalClient::new(&e,&id); let p=proposal(&e,&id);
        assert!(!c.is_active(&p)); c.approve(&p); assert!(c.is_active(&p));
        assert_eq!(c.get(&p).stroops,500); c.revoke(&p); assert!(!c.is_active(&p));
        assert!(c.try_approve(&p).is_err());
    }
    #[test] fn limit_and_expiry() {
        let (e,id)=setup(); let c=ApprovalClient::new(&e,&id); let h=BytesN::from_array(&e,&[1;32]); let to=Address::generate(&e);
        assert!(c.try_propose(&h,&to,&1001,&110).is_err());
        assert!(c.try_propose(&h,&to,&0,&110).is_err());
        assert!(c.try_propose(&h,&to,&1,&100).is_err());
        let p=proposal(&e,&id); c.approve(&p);
        e.ledger().with_mut(|l|l.sequence_number=110);
        assert!(!c.is_active(&p));
    }
    #[test] fn duplicate_approval_and_unique_ids() {
        let (e,id)=setup(); let c=ApprovalClient::new(&e,&id);
        let p=proposal(&e,&id); let q=proposal(&e,&id); assert_ne!(p,q);
        c.approve(&p); assert!(c.try_approve(&p).is_err());
        assert!(!c.is_active(&q));
    }
    #[test] fn missing_auth() {
        let (e,id)=setup(); let c=ApprovalClient::new(&e,&id);
        let p=proposal(&e,&id); e.mock_auths(&[]);
        assert!(c.try_approve(&p).is_err());
        assert!(c.try_revoke(&p).is_err());
        assert!(!c.is_active(&p));
    }
    #[test] fn expired_pending_cannot_approve() {
        let (e,id)=setup(); let c=ApprovalClient::new(&e,&id);
        let p=proposal(&e,&id); e.ledger().with_mut(|l|l.sequence_number=110);
        assert!(c.try_approve(&p).is_err());
    }
}
