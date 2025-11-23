module percepta_nft::marketplace {
    use std::string::String;
    use sui::coin::{Coin, Self};
    use sui::sui::SUI;
    use sui::object::{Self, UID, ID};
    use sui::tx_context::{Self, TxContext};
    use sui::transfer;

    const EInvalidPayment: u64 = 0;

    public struct DataListing has key, store {
        id: UID,
        name: String,
        blob_id: String,     
        price: u64,          
        quality_score: u64,
        description: String,
        creator: address,
    }

    public struct License has key, store {
        id: UID,
        listing_id: ID, 
    }

    public entry fun list_data(
        name: String,
        blob_id: String,
        price: u64,
        quality_score: u64,
        description: String,
        ctx: &mut TxContext
    ) {
        let listing = DataListing {
            id: object::new(ctx),
            name,
            blob_id,
            price,
            quality_score,
            description,
            creator: ctx.sender(),
        };
        transfer::share_object(listing);
    }

    public entry fun buy_access(
        listing: &DataListing,
        payment: Coin<SUI>,
        ctx: &mut TxContext
    ) {
        assert!(coin::value(&payment) >= listing.price, EInvalidPayment);
        transfer::public_transfer(payment, listing.creator);
        let license = License {
            id: object::new(ctx),
            listing_id: object::id(listing),
        };
        transfer::public_transfer(license, ctx.sender());
    }

    // --- V2 SEAL INTEGRATION ---
    // Simplified check: Does this license belong to this listing?
    public fun seal_approve(
        _id: vector<u8>, // We ignore the specific scope ID for this demo
        license: &License, 
        listing: &DataListing
    ): bool {
        // Verify the License unlocks THIS specific listing
        if (object::id(listing) != license.listing_id) {
            return false
        };
        true
    }
}