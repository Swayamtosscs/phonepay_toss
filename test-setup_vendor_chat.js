require('dotenv').config();
const mongoose = require('mongoose');

async function run() {
    try {
        const uri = process.env.MONGO_URI || 'mongodb://localhost:27017/vendor_portal';
        await mongoose.connect(uri);
        console.log('Connected to DB');

        // Update VendorOnboarding
        const db = mongoose.connection.db;
        const updateResult = await db.collection('vp_vendor_onboarding').updateOne(
            {},
            { $set: { spocEmail: 'tempmaila5555@gmail.com', spocName: 'Swayam SPOC' } }
        );
        console.log('Update VendorOnboarding result:', updateResult.modifiedCount);

        // Verify Update
        const doc = await db.collection('vp_vendor_onboarding').findOne({});
        console.log('Onboarding SPOC Email:', doc.spocEmail);

        // Verify SPOC User
        const user = await db.collection('vp_users').findOne({ email: 'tempmaila5555@gmail.com', role: 'SPOC' });
        console.log('SPOC User found:', user ? user.email : 'NOT FOUND');

        process.exit(0);
    } catch (error) {
        console.error('Error:', error);
        process.exit(1);
    }
}

run();
